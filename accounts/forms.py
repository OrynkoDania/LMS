from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError

from .models import Submission, User


class BootstrapFormMixin:
    """Додає Bootstrap-клас до всіх віджетів форми."""

    def _apply_bootstrap(self):
        for field in self.fields.values():
            widget = field.widget
            css = "form-control"
            if isinstance(widget, (forms.CheckboxInput,)):
                css = "form-check-input"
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
