from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError

from .models import Assignment, Course, Lesson, Module, Submission, User


class BootstrapFormMixin:
    """Додає Bootstrap-клас до всіх віджетів форми."""

    def _apply_bootstrap(self):
        for field in self.fields.values():
            widget = field.widget
            css = "form-control"
            if isinstance(widget, (forms.CheckboxInput,)):
                css = "form-check-input"
            elif isinstance(widget, forms.Select):
                css = "form-select"  # випадаючий список має в Bootstrap свій клас
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}".strip()


class RegisterForm(BootstrapFormMixin, UserCreationForm):
    """Реєстрація. Роль не в списку полів — отже, нею завжди стане «student»."""

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")
        labels = {
            "username": "Логін",
            "first_name": "Ім'я",
            "last_name": "Прізвище",
            "email": "Email",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        self.fields["password1"].label = "Пароль"
        self.fields["password2"].label = "Повторіть пароль"
        self._apply_bootstrap()


class ProfileForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")
        labels = {"first_name": "Ім'я", "last_name": "Прізвище", "email": "Email"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()


class SubmissionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Submission
        fields = ("answer",)
        labels = {"answer": "Ваша відповідь"}
        widgets = {"answer": forms.Textarea(attrs={"rows": 8})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()


class GradeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Submission
        fields = ("grade", "feedback")
        labels = {"grade": "Оцінка", "feedback": "Коментар"}
        widgets = {"feedback": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["grade"].required = True
        self._apply_bootstrap()

    def clean_grade(self):
        grade = self.cleaned_data["grade"]
        max_grade = self.instance.assignment.max_grade
        if grade > max_grade:
            raise ValidationError(f"Оцінка не може перевищувати {max_grade}.")
        return grade


# ---------- Створення курсів і матеріалів (викладач / адмін) ----------

class CourseForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Course
        fields = ("title", "description", "teacher")
        labels = {"title": "Назва курсу", "description": "Опис", "teacher": "Викладач"}
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        if user.role == "admin":
            # Адмін обирає викладача зі списку користувачів із роллю teacher
            self.fields["teacher"].queryset = User.objects.filter(role="teacher")
        else:
            # Викладач не обирає: курс автоматично буде його (див. views.course_create)
            del self.fields["teacher"]
        self._apply_bootstrap()


class ModuleForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Module
        fields = ("title", "order")  # course підставляє view з URL
        labels = {"title": "Назва модуля (теми)", "order": "Порядковий номер"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()


class LessonForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Lesson
        fields = ("title", "content", "image", "video_url", "order")  # module підставляє view
        labels = {
            "title": "Назва уроку",
            "content": "Текст уроку",
            "image": "Зображення",
            "video_url": "Посилання на відео",
            "order": "Порядковий номер",
        }
        widgets = {"content": forms.Textarea(attrs={"rows": 8})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()


class AssignmentForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ("title", "description", "max_grade", "due_date")  # lesson підставляє view
        labels = {
            "title": "Назва завдання",
            "description": "Умова",
            "max_grade": "Максимальна оцінка",
            "due_date": "Термін здачі (необов'язково)",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 6}),
            # type="datetime-local" вмикає в браузері вибір дати й часу
            "due_date": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["max_grade"].widget.attrs["min"] = 1
        self._apply_bootstrap()

    def clean_max_grade(self):
        # 0 не можна: у профілі оцінка ділиться на max_grade
        max_grade = self.cleaned_data["max_grade"]
        if max_grade < 1:
            raise ValidationError("Максимальна оцінка має бути не менше 1.")
        return max_grade
