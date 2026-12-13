from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db import IntegrityError, transaction
from django.db.models import ExpressionWrapper, DurationField, F, Q
from django.shortcuts import get_object_or_404
from django.utils.cache import add_never_cache_headers
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.cache import never_cache
from rest_framework import permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import Route, Run, Team
from .serializers import AnswerData, LoginData, RegistrationData, ScanData, serialize_run, serialize_stations
from .services import Conflict, get_team, start_run, submit_answer, unlock_station


def identity(user):
    if not user.is_authenticated:
        return {"user": None}
    team = getattr(user, "team", None)
    return {"user": {
        "username": user.get_username(), "organizer": user.is_staff,
        "team": {"name": team.name} if team else None,
    }}


@ensure_csrf_cookie
@never_cache
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def session_info(request):
    return Response(identity(request.user))


@method_decorator(csrf_protect, name="dispatch")
class AuthView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        add_never_cache_headers(response)
        return response


class SignIn(AuthView):
    def post(self, request):
        form = LoginData(data=request.data)
        form.is_valid(raise_exception=True)
        user = authenticate(request, **form.validated_data)
        if user is None:
            return Response({"detail": "Проверьте логин и пароль."}, status=status.HTTP_400_BAD_REQUEST)
        login(request, user)
        return Response(identity(user))


class SignUp(AuthView):
    def post(self, request):
        form = RegistrationData(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        try:
            with transaction.atomic():
                user = get_user_model().objects.create_user(data["username"], password=data["password"])
                Team.objects.create(captain=user, name=data["team_name"])
        except IntegrityError as exc:
            raise Conflict("Логин или название команды уже заняты.") from exc
        login(request, user)
        return Response(identity(user), status=status.HTTP_201_CREATED)


@api_view(["POST"])
def sign_out(request):
    logout(request)
    return Response({"user": None})


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def routes(request):
    available = Q(published=True)
    team = getattr(request.user, "team", None)
    if team:
        available |= Q(runs__team=team)
    return Response([
        {"id": route.pk, "title": route.title, "description": route.description,
         "station_count": len(route.stations.all())}
        for route in Route.objects.filter(available).distinct().prefetch_related("stations")
    ])


def visible_route(request, route_id):
    available = Q(published=True)
    team = getattr(request.user, "team", None)
    if team:
        available |= Q(runs__team=team)
    return get_object_or_404(Route.objects.filter(available).distinct(), pk=route_id)


@never_cache
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def route_detail(request, route_id):
    route = visible_route(request, route_id)
    team = getattr(request.user, "team", None)
    run = Run.objects.filter(route=route, team=team).first() if team else None
    stations = serialize_stations(route.stations.select_related("task")) if run is None else []
    return Response({
        "id": route.pk, "title": route.title, "description": route.description,
        "stations": stations, "run": serialize_run(run),
        "ready": route.published and bool(stations) and all(station["points"] for station in stations),
    })


@api_view(["POST"])
def start(request, route_id):
    run, created = start_run(get_team(request.user), route_id)
    return Response(serialize_run(run), status=201 if created else 200)


@api_view(["POST"])
def scan(request, route_id):
    data = ScanData(data=request.data)
    data.is_valid(raise_exception=True)
    run = unlock_station(get_team(request.user), route_id, data.validated_data["code"])
    return Response(serialize_run(run))


@api_view(["POST"])
def answer(request, route_id, visit_id):
    data = AnswerData(data=request.data)
    data.is_valid(raise_exception=True)
    run = submit_answer(get_team(request.user), route_id, visit_id, data.validated_data["option"])
    return Response(serialize_run(run))


@never_cache
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def leaderboard(request, route_id):
    route = visible_route(request, route_id)
    search = request.query_params.get("q", "").strip()[:60]
    rows = (route.runs.filter(finished_at__isnull=False)
            .select_related("team")
            .annotate(elapsed=ExpressionWrapper(F("finished_at") - F("started_at"), output_field=DurationField()))
            .order_by("-score", "elapsed", "finished_at", "id"))
    return Response([
        {"rank": rank, "team": run.team.name, "score": run.score,
         "duration_seconds": run.duration}
        for rank, run in enumerate(rows, start=1) if search.casefold() in run.team.name.casefold()
    ])
