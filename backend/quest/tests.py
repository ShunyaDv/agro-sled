from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db.models import F
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Route, Run, Team


class QuestFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=open_output())
        cls.route = Route.objects.get(title="Полевой практикум")
        user_model = get_user_model()
        cls.user = user_model.objects.create_user("test_captain", password="quest-test-phrase")
        cls.team = Team.objects.create(captain=cls.user, name="Тестовая команда")
        cls.org = user_model.objects.create_superuser("test_organizer", password="quest-test-admin")

    def setUp(self):
        self.api = APIClient()
        self.base = f"/api/routes/{self.route.pk}/"
        self.stations = list(self.route.stations.all())

    def test_complete_run_and_retry_without_duplicate_points(self):
        self.api.force_login(self.user)
        self.assertEqual(self.api.post(self.base + "start/").status_code, 201)
        self.assertEqual(self.api.post(self.base + "start/").status_code, 200)
        for index, (station, option) in enumerate(zip(self.stations, [0, 0, 2], strict=True)):
            opened = self.api.post(self.base + "scan/", {"code": station.qr_code}).json()
            visit = opened["stations"][index]
            self.assertIn("question", visit)
            self.assertNotIn("correct", visit)
            answer_url = self.base + f"visits/{visit['id']}/answer/"
            self.assertEqual(self.api.post(answer_url, {"option": option}).status_code, 200)
            result = self.api.post(answer_url, {"option": option}).json()
            self.assertEqual(result["completed"], index + 1)
            self.assertEqual(self.api.post(answer_url, {"option": (option + 1) % 3}).status_code, 409)
        self.assertEqual(result["score"], 20)
        self.assertTrue(result["finished_at"])
        self.assertEqual(Run.objects.get(team=self.team).score, 20)

    def test_out_of_order_scan_and_locked_answer(self):
        self.api.force_login(self.user)
        started = self.api.post(self.base + "start/").json()
        first_id = started["stations"][0]["id"]
        self.assertNotIn("question", started["stations"][0])
        self.assertEqual(self.api.post(self.base + "scan/", {"code": self.stations[1].qr_code}).status_code, 409)
        self.assertEqual(self.api.post(self.base + "scan/", {"code": "invalid"}).status_code, 400)
        self.assertEqual(self.api.post(self.base + f"visits/{first_id}/answer/", {"option": 0}).status_code, 409)
        self.assertEqual(self.api.post(self.base + f"visits/{first_id}/answer/", {"option": 100}).status_code, 400)

    def test_role_boundaries_and_printable_qr(self):
        self.assertEqual(self.api.post(self.base + "start/").status_code, 403)
        self.api.force_login(self.user)
        other = Run.objects.exclude(team=self.team).first().visits.first()
        self.assertEqual(self.api.post(self.base + f"visits/{other.pk}/answer/", {"option": 0}).status_code, 404)
        image_url = f"/admin/quest/station/{self.stations[0].pk}/qr/image/"
        self.assertEqual(self.api.get(image_url).status_code, 302)
        self.api.force_login(self.org)
        self.assertEqual(self.api.post(self.base + "start/").status_code, 403)
        image = self.api.get(image_url)
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image["Content-Type"], "image/svg+xml")

    def test_leaderboard_keeps_place_on_search(self):
        self.assertEqual(
            [row["team"] for row in self.api.get(self.base + "leaderboard/").json()],
            ["АгроЛаб", "Зелёный курс", "Почвоведы"],
        )
        self.assertEqual(self.api.get(self.base + "leaderboard/", {"q": "КУРС"}).json()[0]["rank"], 2)

    def test_edits_do_not_change_active_run(self):
        self.api.force_login(self.user)
        self.api.post(self.base + "start/")
        task = self.stations[0].task
        type(task).objects.filter(pk=task.pk).update(points=F("points") + 5)
        opened = self.api.post(self.base + "scan/", {"code": self.stations[0].qr_code}).json()
        self.assertEqual(opened["stations"][0]["points"], 10)

    def test_authentication_requires_csrf_and_creates_team(self):
        api = APIClient(enforce_csrf_checks=True)
        data = {"username": "newcaptain", "team_name": "Новая команда", "password": "Apricot-pasture-907"}
        self.assertEqual(api.post("/api/auth/register/", data).status_code, 403)
        api.get("/api/session/")
        header = {"HTTP_X_CSRFTOKEN": api.cookies["csrftoken"].value}
        self.assertEqual(api.post("/api/auth/register/", data, **header).status_code, 201)
        self.assertEqual(api.get("/api/session/").json()["user"]["team"]["name"], "Новая команда")
        header["HTTP_X_CSRFTOKEN"] = api.cookies["csrftoken"].value
        self.assertEqual(api.post("/api/auth/logout/", {}, **header).status_code, 200)
        self.assertEqual(api.post("/api/auth/login/", {k: data[k] for k in ("username", "password")}, **header).status_code, 200)


def open_output():
    from io import StringIO

    return StringIO()
