from datetime import timedelta
import uuid

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from quest.models import Route, Station, Task, Team
from quest.services import start_run, submit_answer, unlock_station


QUESTIONS = [
    (
        "Аллея агрономов", "Карточка у старта маршрута",
        "Как называется чередование культур на одном поле по годам?",
        ["Севооборот", "Пикировка", "Мульчирование"], 0,
        "Севооборот позволяет менять культуры на участке и регулировать нагрузку на почву.",
    ),
    (
        "Почвенная лаборатория", "Карточка у входа в учебный корпус",
        "Как называется органическая часть почвы, которая образуется при разложении остатков растений и животных?",
        ["Песок", "Гумус", "Глина"], 1,
        "Гумус образуется из органических остатков и влияет на плодородие почвы.",
    ),
    (
        "Опытное поле", "Карточка у финишного стенда",
        "У какой культуры плод называется зерновкой?",
        ["Подсолнечник", "Горох", "Пшеница"], 2,
        "Зерновка характерна для злаков, в том числе для пшеницы.",
    ),
]
RESULTS = [
    ("agrolab", "АгроЛаб", [0, 1, 2], 522),
    ("green", "Зелёный курс", [0, 1, 2], 666),
    ("soil", "Почвоведы", [0, 0, 2], 451),
]


class Command(BaseCommand):
    help = "Добавить учебный маршрут и три завершённых демонстрационных прохождения."

    @transaction.atomic
    def handle(self, *args, **options):
        route, created = Route.objects.get_or_create(
            title="Полевой практикум",
            defaults={
                "description": "Севооборот, почва и зерновые культуры. Три точки для первого прохождения.",
                "published": True,
            },
        )
        if not created:
            self.stdout.write("Демо-маршрут уже существует. Текущие данные сохранены.")
            return

        for number, (title, location, question, answers, correct, explanation) in enumerate(QUESTIONS, 1):
            station = Station.objects.create(
                route=route, number=number, title=title, location=location,
                qr_code=uuid.uuid5(uuid.NAMESPACE_URL, f"agro-sled-demo/field/{number}"),
            )
            Task.objects.create(
                station=station, question=question, option_a=answers[0], option_b=answers[1],
                option_c=answers[2], correct=correct, explanation=explanation, points=10,
            )

        user_model = get_user_model()
        for username, name, answers, seconds in RESULTS:
            if user_model.objects.filter(username=f"seed_{username}").exists() or Team.objects.filter(name__iexact=name).exists():
                raise CommandError("Имя демонстрационной команды уже занято.")
            user = user_model.objects.create_user(username=f"seed_{username}", is_active=False)
            team = Team.objects.create(captain=user, name=name)
            run, _ = start_run(team, route.pk)
            for station, answer in zip(route.stations.all(), answers, strict=True):
                unlock_station(team, route.pk, station.qr_code)
                visit = run.visits.get(station=station)
                submit_answer(team, route.pk, visit.pk, answer)

            finish = timezone.now() - timedelta(hours=1)
            run.refresh_from_db()
            run.started_at = finish - timedelta(seconds=seconds)
            run.finished_at = finish
            run.save(update_fields=["started_at", "finished_at"])
            for index, visit in enumerate(run.visits.all(), 1):
                visit.answered_at = run.started_at + timedelta(seconds=seconds * index / len(QUESTIONS))
                visit.unlocked_at = visit.answered_at - timedelta(seconds=10)
                visit.save(update_fields=["answered_at", "unlocked_at"])

        self.stdout.write(self.style.SUCCESS("Демо-маршрут готов. Команду для прохождения зарегистрируйте на сайте."))
        for station in route.stations.all():
            self.stdout.write(f"{station.number}. {station.title}: /scan/{station.qr_code}?route={route.pk}")
