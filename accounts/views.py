from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, ExpressionWrapper, F, FloatField, Max, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView

from .forms import (
    AssignmentForm,
    CourseForm,
    GradeForm,
    LessonForm,
    ModuleForm,
    ProfileForm,
    RegisterForm,
    SubmissionForm,
)
from .models import Assignment, Course, Lesson, Module, Submission, User


# ---------- Допоміжний декоратор для ролей ----------

def role_required(*roles):
    """Пускає на сторінку лише користувачів із вказаними ролями.
    Використання: @role_required("teacher", "admin")"""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.user.role not in roles:
                raise PermissionDenied  # відповідь 403 «Заборонено»
            return view(request, *args, **kwargs)

        # login_required обгортає зовні: спочатку перевіряємо, що користувач увійшов
        return login_required(wrapper)

    return decorator


def _is_course_owner(user, course):
    """Адмін керує всім, викладач — лише своїми курсами."""
    return user.role == "admin" or (user.role == "teacher" and course.teacher_id == user.id)


# ---------- Лендінг, кабінет та автентифікація ----------

class LandingView(TemplateView):
    template_name = "pages/landing.html"


@login_required
def home(request):
    # Шість найновіших курсів для віджета «нові курси»
    courses = Course.objects.select_related("teacher").order_by("-created_at")[:6]
    return render(request, "lms/home.html", {"courses": courses})


def register(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()  # роль за замовчуванням — student
            login(request, user)  # одразу входимо під новим акаунтом
            messages.success(request, "Ласкаво просимо до EduFlow!")
            return redirect("home")
    else:
        form = RegisterForm()
    return render(request, "pages/register.html", {"form": form})


@login_required
def profile(request):
    user = request.user

    if request.method == "POST":
        # instance=user — редагуємо існуючого користувача, а не створюємо нового
        form = ProfileForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "Профіль оновлено.")
            return redirect("profile")
    else:
        form = ProfileForm(instance=user)

    context = {"form": form}

    if user.role == "student":
        graded = user.submissions.filter(grade__isnull=False)
        context["graded_count"] = graded.count()
        # Середній відсоток від максимальної оцінки (max_grade у завдань може бути різним)
        avg = graded.aggregate(
            avg=Avg(
                ExpressionWrapper(
                    F("grade") * 100.0 / F("assignment__max_grade"),
                    output_field=FloatField(),
                )
            )
        )["avg"]
        context["avg_grade"] = f"{round(avg)}%" if avg is not None else None
    else:
        pending = Submission.objects.filter(grade__isnull=True)
        if user.role != "admin":
            pending = pending.filter(assignment__lesson__module__course__teacher=user)
        context["pending_count"] = pending.count()

    return render(request, "lms/profile.html", context)


# ---------- Курси та уроки ----------

@login_required
def course_list(request):
    courses = Course.objects.select_related("teacher")  # одним запитом підтягуємо викладачів

    # Форма пошуку в хедері надсилає ?q=...
    q = request.GET.get("q", "").strip()
    if q:
        courses = courses.filter(Q(title__icontains=q) | Q(description__icontains=q))

    return render(request, "lms/course_list.html", {"courses": courses, "q": q})


@login_required
def course_detail(request, pk):
    course = get_object_or_404(Course, pk=pk)
    # prefetch_related — підтягує модулі та їхні уроки заздалегідь, без зайвих запитів у шаблоні
    modules = course.modules.prefetch_related("lessons")
    # can_edit вирішує, чи показувати кнопки «Додати» в шаблоні
    context = {
        "course": course,
        "modules": modules,
        "can_edit": _is_course_owner(request.user, course),
    }
    return render(request, "lms/course_detail.html", context)


@login_required
def lesson_detail(request, pk):
    lesson = get_object_or_404(Lesson.objects.select_related("module__course"), pk=pk)
    context = {
        "lesson": lesson,
        "can_edit": _is_course_owner(request.user, lesson.module.course),
    }
    return render(request, "lms/lesson_detail.html", context)


# ---------- Завдання (студент) ----------

@login_required
def assignment_detail(request, pk):
    assignment = get_object_or_404(Assignment, pk=pk)
    # Чи здавав цей студент уже це завдання? (.first() поверне None, якщо ні)
    submission = Submission.objects.filter(
        assignment=assignment, student=request.user
    ).first()

    form = None
    if request.user.role == "student" and submission is None:
        if request.method == "POST":
            form = SubmissionForm(request.POST)
            if form.is_valid():
                new_submission = form.save(commit=False)  # поки не зберігаємо в БД
                new_submission.assignment = assignment    # дописуємо поля, яких немає у формі
                new_submission.student = request.user
                new_submission.save()
                messages.success(request, "Роботу здано!")
                return redirect("assignment_detail", pk=pk)
        else:
            form = SubmissionForm()

    context = {"assignment": assignment, "submission": submission, "form": form}
    return render(request, "lms/assignment_detail.html", context)


@role_required("student")
def my_grades(request):
    submissions = (
        Submission.objects.filter(student=request.user)
        .select_related("assignment")
        .order_by("-submitted_at")
    )
    return render(request, "lms/my_grades.html", {"submissions": submissions})


# ---------- Оцінювання (викладач / адмін) ----------

@role_required("teacher", "admin")
def submission_list(request, assignment_id):
    assignment = get_object_or_404(
        Assignment.objects.select_related("lesson__module__course"), pk=assignment_id
    )
    if not _is_course_owner(request.user, assignment.lesson.module.course):
        raise PermissionDenied

    submissions = assignment.submissions.select_related("student")
    return render(
        request,
        "lms/submission_list.html",
        {"assignment": assignment, "submissions": submissions},
    )


@role_required("teacher", "admin")
def grade_submission(request, pk):
    submission = get_object_or_404(
        Submission.objects.select_related("assignment__lesson__module__course", "student"),
        pk=pk,
    )
    if not _is_course_owner(request.user, submission.assignment.lesson.module.course):
        raise PermissionDenied

    if request.method == "POST":
        form = GradeForm(request.POST, instance=submission)
        if form.is_valid():
            form.save()
            messages.success(request, "Оцінку збережено.")
            return redirect("submission_list", assignment_id=submission.assignment_id)
    else:
        form = GradeForm(instance=submission)
    return render(request, "lms/grade_submission.html", {"form": form, "submission": submission})


# ---------- Створення курсів і матеріалів (викладач / адмін) ----------

def _next_order(queryset):
    """Наступний порядковий номер: найбільший наявний + 1 (або 1, якщо список порожній)."""
    return (queryset.aggregate(last=Max("order"))["last"] or 0) + 1


def _render_form(request, form, heading, cancel_url):
    """Усі чотири сторінки створення використовують один шаблон."""
    context = {"form": form, "heading": heading, "cancel_url": cancel_url}
    return render(request, "lms/object_form.html", context)


@role_required("teacher", "admin")
def course_create(request):
    # request.POST or None: при GET форма порожня, при POST заповнена даними
    form = CourseForm(request.POST or None, user=request.user)
    if form.is_valid():  # для порожньої (GET) форми завжди False
        course = form.save(commit=False)  # ще не записуємо в БД
        if request.user.role == "teacher":
            course.teacher = request.user
        course.save()
        messages.success(request, "Курс створено. Тепер додайте модулі.")
        return redirect("course_detail", pk=course.pk)
    return _render_form(request, form, "Новий курс", reverse("course_list"))


@role_required("teacher", "admin")
def module_create(request, course_pk):
    course = get_object_or_404(Course, pk=course_pk)
    if not _is_course_owner(request.user, course):
        raise PermissionDenied  # чужий курс змінювати не можна

    form = ModuleForm(request.POST or None, initial={"order": _next_order(course.modules)})
    if form.is_valid():
        module = form.save(commit=False)
        module.course = course
        module.save()
        messages.success(request, "Модуль додано.")
        return redirect("course_detail", pk=course.pk)
    return _render_form(
        request, form, f"Новий модуль: {course.title}", reverse("course_detail", args=[course.pk])
    )


@role_required("teacher", "admin")
def lesson_create(request, module_pk):
    module = get_object_or_404(Module.objects.select_related("course"), pk=module_pk)
    if not _is_course_owner(request.user, module.course):
        raise PermissionDenied

    # request.FILES потрібен, щоб отримати завантажене зображення
    form = LessonForm(
        request.POST or None,
        request.FILES or None,
        initial={"order": _next_order(module.lessons)},
    )
    if form.is_valid():
        lesson = form.save(commit=False)
        lesson.module = module
        lesson.save()
        messages.success(request, "Урок додано.")
        return redirect("lesson_detail", pk=lesson.pk)
    return _render_form(
        request, form, f"Новий урок: {module.title}", reverse("course_detail", args=[module.course.pk])
    )


@role_required("teacher", "admin")
def assignment_create(request, lesson_pk):
    lesson = get_object_or_404(Lesson.objects.select_related("module__course"), pk=lesson_pk)
    if not _is_course_owner(request.user, lesson.module.course):
        raise PermissionDenied

    form = AssignmentForm(request.POST or None)
    if form.is_valid():
        assignment = form.save(commit=False)
        assignment.lesson = lesson
        assignment.save()
        messages.success(request, "Завдання додано.")
        return redirect("lesson_detail", pk=lesson.pk)
    return _render_form(
        request, form, f"Нове завдання: {lesson.title}", reverse("lesson_detail", args=[lesson.pk])
    )


# ---------- Налаштування: акаунти (лише адмін) ----------

@role_required("admin")
def user_list(request):
    q = request.GET.get("q", "").strip()
    users = User.objects.order_by("username")

    if q:
        # Фільтруємо в Python: SQLite в icontains не ігнорує регістр кирилиці
        words = q.casefold().split()
        users = [
            u for u in users
            if all(
                word in f"{u.username} {u.first_name} {u.last_name} {u.email}".casefold()
                for word in words
            )
        ]

    return render(request, "lms/user_list.html", {"accounts": users, "q": q})


@role_required("admin")
@require_POST  # роль змінюється тільки POST-запитом, не переходом за посиланням
def set_role(request, pk):
    account = get_object_or_404(User, pk=pk)
    role = request.POST.get("role")

    # Дозволено лише student <-> teacher; акаунти адмінів не чіпаємо
    if account.role == "admin" or role not in ("student", "teacher"):
        raise PermissionDenied

    account.role = role
    account.save(update_fields=["role"])
    messages.success(request, f"{account.username}: нова роль — {account.get_role_display()}.")

    # Повертаємо адміна до того самого результату пошуку
    url = reverse("user_list")
    q = request.POST.get("q", "")
    if q:
        url += "?" + urlencode({"q": q})
    return redirect(url)
