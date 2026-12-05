from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

# Без app_name: у шаблонах (layout.html, landing.html) і в views
# використовуються прості імена — "home", "profile", "course_list" тощо.
urlpatterns = [
    # Головна (лендінг) і кабінет
    path("", views.LandingView.as_view(), name="landing"),
    path("dashboard/", views.home, name="home"),

    # Автентифікація
    path("register/", views.register, name="register"),
    # Вхід і вихід — готові в'юхи Django (шаблон: templates/registration/login.html)
    path("login/", auth_views.LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("profile/", views.profile, name="profile"),

    # Курси та уроки
    path("courses/", views.course_list, name="course_list"),
    path("courses/<int:pk>/", views.course_detail, name="course_detail"),
    path("lessons/<int:pk>/", views.lesson_detail, name="lesson_detail"),

    # Створення (викладач / адмін)
    path("courses/new/", views.course_create, name="course_create"),
    path("courses/<int:course_pk>/modules/new/", views.module_create, name="module_create"),
    path("modules/<int:module_pk>/lessons/new/", views.lesson_create, name="lesson_create"),
    path("lessons/<int:lesson_pk>/assignments/new/", views.assignment_create, name="assignment_create"),

    # Налаштування (лише адмін)
    path("settings/users/", views.user_list, name="user_list"),
    path("settings/users/<int:pk>/role/", views.set_role, name="set_role"),

    # Завдання (студент)
    path("assignments/<int:pk>/", views.assignment_detail, name="assignment_detail"),
    path("my-grades/", views.my_grades, name="my_grades"),

    # Оцінювання (викладач / адмін)
    path("assignments/<int:assignment_id>/submissions/", views.submission_list, name="submission_list"),
    path("submissions/<int:pk>/grade/", views.grade_submission, name="grade_submission"),
]
