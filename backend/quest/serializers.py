from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers


class LoginData(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class RegistrationData(LoginData):
    username = serializers.CharField(max_length=150, validators=[UnicodeUsernameValidator()])
    team_name = serializers.CharField(min_length=2, max_length=60)

    def validate(self, attrs):
        candidate = get_user_model()(username=attrs["username"])
        try:
            password_validation.validate_password(attrs["password"], candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs


class ScanData(serializers.Serializer):
    code = serializers.UUIDField()


class AnswerData(serializers.Serializer):
    option = serializers.IntegerField(min_value=0, max_value=2)


def serialize_stations(stations):
    return [
        {"number": station.number, "title": station.title, "location": station.location,
         "points": station.task.points if hasattr(station, "task") else 0}
        for station in stations
    ]


def serialize_run(run):
    if run is None:
        return None

    visits = list(run.visits.all())
    current = next((visit for visit in visits if visit.answered_at is None), None)
    stations = []
    for visit in visits:
        station = {key: visit.snapshot[key] for key in ("title", "location", "points")}
        station.update(id=visit.pk, number=visit.number, earned=visit.earned)
        station["status"] = "complete" if visit.answered_at else (
            "current" if visit == current else "locked"
        )
        if visit == current and visit.unlocked_at:
            station["question"] = visit.snapshot["question"]
            station["options"] = visit.snapshot["options"]
        if visit.answered_at:
            station["correct"] = visit.answer == visit.snapshot["correct"]
            station["explanation"] = visit.snapshot["explanation"]
        stations.append(station)

    return {
        "started_at": run.started_at, "finished_at": run.finished_at,
        "duration_seconds": run.duration, "score": run.score,
        "total_points": sum(station["points"] for station in stations),
        "completed": sum(station["status"] == "complete" for station in stations),
        "stations": stations,
    }
