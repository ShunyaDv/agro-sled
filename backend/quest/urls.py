from django.urls import path

from . import views

urlpatterns = [
    path("session/", views.session_info),
    path("auth/login/", views.SignIn.as_view()),
    path("auth/register/", views.SignUp.as_view()),
    path("auth/logout/", views.sign_out),
    path("routes/", views.routes),
    path("routes/<int:route_id>/", views.route_detail),
    path("routes/<int:route_id>/start/", views.start),
    path("routes/<int:route_id>/scan/", views.scan),
    path("routes/<int:route_id>/visits/<int:visit_id>/answer/", views.answer),
    path("routes/<int:route_id>/leaderboard/", views.leaderboard),
]
