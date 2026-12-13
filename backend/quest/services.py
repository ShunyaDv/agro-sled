from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied

from .models import Route, Run, Visit


class Conflict(APIException):
    status_code = 409
    default_code = "quest_conflict"


def get_team(user):
    team = getattr(user, "team", None)
    if team is None:
        raise PermissionDenied("Для прохождения войдите под учётной записью команды.")
    return team


@transaction.atomic
def start_run(team, route_id):
    existing = Run.objects.filter(team=team, route_id=route_id).first()
    if existing is not None:
        return existing, False

    route = get_object_or_404(Route, pk=route_id, published=True)
    stations = list(route.stations.select_related("task"))
    if not stations or any(not hasattr(station, "task") for station in stations):
        raise Conflict("Организатор ещё не подготовил все задания маршрута.")

    run = Run.objects.create(team=team, route=route)
    Visit.objects.bulk_create([
        Visit(run=run, station=station, number=station.number, snapshot={
            "title": station.title, "location": station.location,
            "qr_code": str(station.qr_code), "question": station.task.question,
            "options": station.task.options, "correct": station.task.correct,
            "points": station.task.points, "explanation": station.task.explanation,
        })
        for station in stations
    ])
    return run, True


@transaction.atomic
def unlock_station(team, route_id, code):
    run = Run.objects.filter(team=team, route_id=route_id).first()
    if not run:
        raise Conflict("Сначала начните маршрут.")
    visit = run.visits.filter(snapshot__qr_code=str(code)).first()
    if visit is None:
        raise Conflict("Этот код не принадлежит вашему прохождению.")
    if visit.answered_at:
        return run
    if visit != run.visits.filter(answered_at__isnull=True).first():
        raise Conflict("Сначала пройдите предыдущие точки маршрута.")
    if visit.unlocked_at is None:
        visit.unlocked_at = timezone.now()
        visit.save(update_fields=["unlocked_at"])
    return run


@transaction.atomic
def submit_answer(team, route_id, visit_id, option):
    visit = get_object_or_404(
        Visit.objects.select_related("run"), pk=visit_id,
        run__team=team, run__route_id=route_id,
    )
    run = visit.run
    if visit.answered_at:
        if visit.answer == option:
            return run
        raise Conflict("Ответ на этой точке уже принят.")
    if not visit.unlocked_at or visit != run.visits.filter(answered_at__isnull=True).first():
        raise Conflict("Откройте текущую точку с помощью QR-кода.")

    visit.answer = option
    visit.answered_at = timezone.now()
    visit.earned = visit.snapshot["points"] if option == visit.snapshot["correct"] else 0
    visit.save(update_fields=["answer", "answered_at", "earned"])
    run.score += visit.earned
    if not run.visits.filter(answered_at__isnull=True).exists():
        run.finished_at = visit.answered_at
    run.save(update_fields=["score", "finished_at"])
    return run
