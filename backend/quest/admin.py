from django.conf import settings
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import path, reverse
from django.utils.html import format_html
from qrcode import make
from qrcode.image.svg import SvgPathImage

from .models import Route, Run, Station, Task, Team, Visit

admin.site.site_header = "АгроСлед · организатор"
admin.site.site_title = "АгроСлед"
admin.site.index_title = "Управление квестом"
admin.site.site_url = "/"


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ["title", "published"]
    list_filter = ["published"]
    search_fields = ["title", "description"]


class TaskInline(admin.StackedInline):
    model = Task
    extra = 1
    max_num = 1


@admin.register(Station)
class StationAdmin(admin.ModelAdmin):
    list_display = ["title", "route", "number", "location", "qr_link"]
    list_filter = ["route"]
    search_fields = ["title", "location"]
    readonly_fields = ["qr_code", "qr_link"]
    inlines = [TaskInline]

    @admin.display(description="QR для печати")
    def qr_link(self, obj):
        if not obj.pk:
            return "Сохраните точку"
        url = reverse("admin:quest_station_qr", args=[obj.pk])
        return format_html('<a href="{}">Открыть карточку QR</a>', url)

    def get_urls(self):
        return [
            path("<int:pk>/qr/", self.admin_site.admin_view(self.qr_card), name="quest_station_qr"),
            path("<int:pk>/qr/image/", self.admin_site.admin_view(self.qr_image), name="quest_station_qr_image"),
        ] + super().get_urls()

    def qr_station(self, request, pk):
        station = get_object_or_404(Station, pk=pk)
        if not self.has_view_or_change_permission(request, station):
            raise PermissionDenied
        public_base = settings.PUBLIC_URL or request.build_absolute_uri("/").rstrip("/")
        return station, f"{public_base}/scan/{station.qr_code}?route={station.route_id}"

    def qr_card(self, request, pk):
        station, destination = self.qr_station(request, pk)
        return render(request, "quest/qr.html", {
            "station": station, "destination": destination,
            "image": reverse("admin:quest_station_qr_image", args=[pk]),
            "back": reverse("admin:quest_station_change", args=[pk]),
        })

    def qr_image(self, request, pk):
        _, destination = self.qr_station(request, pk)
        qr = make(destination, image_factory=SvgPathImage)
        return HttpResponse(qr.to_string(), content_type="image/svg+xml")


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ["station", "question", "points"]
    list_filter = ["station__route"]
    search_fields = ["question", "station__title"]


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ["name", "captain"]
    search_fields = ["name", "captain__username"]


class ResultsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Run)
class RunAdmin(ResultsAdmin):
    list_display = ["team", "route", "started_at", "finished_at", "score"]
    list_filter = ["route", "finished_at"]
    search_fields = ["team__name"]


@admin.register(Visit)
class VisitAdmin(ResultsAdmin):
    list_display = ["run", "number", "unlocked_at", "answered_at", "earned"]
    list_filter = ["run__route"]
    search_fields = ["run__team__name"]
