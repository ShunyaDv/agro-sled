import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone


class Route(models.Model):
    title = models.CharField("название", max_length=120, unique=True)
    description = models.TextField("описание")
    published = models.BooleanField("опубликован", default=False)

    class Meta:
        ordering = ["id"]
        verbose_name = "маршрут"
        verbose_name_plural = "маршруты"

    def __str__(self):
        return self.title


class Station(models.Model):
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="stations", verbose_name="маршрут")
    number = models.PositiveSmallIntegerField("порядок")
    title = models.CharField("название", max_length=100)
    location = models.CharField("ориентир", max_length=220)
    qr_code = models.UUIDField("код точки", default=uuid.uuid4, unique=True, editable=False)

    class Meta:
        ordering = ["number"]
        verbose_name = "точка"
        verbose_name_plural = "точки"
        constraints = [
            models.UniqueConstraint(fields=["route", "number"], name="unique_route_station_number"),
            models.CheckConstraint(condition=Q(number__gte=1), name="positive_station_number"),
        ]

    def __str__(self):
        return f"{self.route} / {self.number}. {self.title}"


class Task(models.Model):
    class Answer(models.IntegerChoices):
        FIRST = 0, "Первый"
        SECOND = 1, "Второй"
        THIRD = 2, "Третий"

    station = models.OneToOneField(Station, on_delete=models.CASCADE, related_name="task", verbose_name="точка")
    question = models.TextField("вопрос")
    option_a = models.CharField("первый вариант", max_length=160)
    option_b = models.CharField("второй вариант", max_length=160)
    option_c = models.CharField("третий вариант", max_length=160)
    correct = models.PositiveSmallIntegerField("верный вариант", choices=Answer)
    points = models.PositiveSmallIntegerField("баллы")
    explanation = models.TextField("пояснение к ответу", blank=True)

    class Meta:
        verbose_name = "задание"
        verbose_name_plural = "задания"
        constraints = [
            models.CheckConstraint(condition=Q(points__gte=1), name="positive_task_points"),
            models.CheckConstraint(condition=Q(correct__range=(0, 2)), name="task_answer_range"),
        ]

    @property
    def options(self):
        return [self.option_a, self.option_b, self.option_c]

    def clean(self):
        from django.core.exceptions import ValidationError

        if len({option.strip().casefold() for option in self.options}) != 3:
            raise ValidationError("Все три варианта ответа должны отличаться.")

    def __str__(self):
        return f"Задание · {self.station}"


class Team(models.Model):
    captain = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team", verbose_name="капитан")
    name = models.CharField("название", max_length=60)

    class Meta:
        verbose_name = "команда"
        verbose_name_plural = "команды"
        constraints = [models.UniqueConstraint(Lower("name"), name="unique_team_name")]

    def __str__(self):
        return self.name


class Run(models.Model):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="runs", verbose_name="команда")
    route = models.ForeignKey(Route, on_delete=models.PROTECT, related_name="runs", verbose_name="маршрут")
    started_at = models.DateTimeField("старт", default=timezone.now)
    finished_at = models.DateTimeField("финиш", null=True, blank=True)
    score = models.PositiveIntegerField("баллы", default=0)

    class Meta:
        verbose_name = "прохождение"
        verbose_name_plural = "прохождения"
        constraints = [
            models.UniqueConstraint(fields=["team", "route"], name="unique_team_route_run"),
            models.CheckConstraint(condition=Q(finished_at__isnull=True) | Q(finished_at__gte=F("started_at")), name="run_duration_nonnegative"),
        ]

    @property
    def duration(self):
        end = self.finished_at or timezone.now()
        return max(0, int((end - self.started_at).total_seconds()))

    def __str__(self):
        return f"{self.team} / {self.route}"


class Visit(models.Model):
    run = models.ForeignKey(Run, on_delete=models.CASCADE, related_name="visits", verbose_name="прохождение")
    station = models.ForeignKey(Station, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="исходная точка")
    number = models.PositiveSmallIntegerField("порядок")
    snapshot = models.JSONField("снимок точки и задания")
    unlocked_at = models.DateTimeField("открыто", null=True, blank=True)
    answered_at = models.DateTimeField("ответ сохранён", null=True, blank=True)
    answer = models.PositiveSmallIntegerField("выбранный вариант", null=True, blank=True)
    earned = models.PositiveSmallIntegerField("начислено баллов", default=0)

    class Meta:
        ordering = ["number"]
        verbose_name = "запись прохождения точки"
        verbose_name_plural = "записи прохождения точек"
        constraints = [
            models.UniqueConstraint(fields=["run", "number"], name="unique_run_visit_number"),
        ]

    def __str__(self):
        return f"{self.run}, точка {self.number}"
