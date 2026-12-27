from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.contrib.auth.forms import UserCreationForm

from task_manager.models import Task, TaskType, Worker


class TaskForm(forms.ModelForm):
    assignees = forms.ModelMultipleChoiceField(
        queryset=get_user_model().objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = Task
        fields = (
            "name",
            "description",
            "deadline",
            "priority",
            "task_type",
            "assignees",
        )
        widgets = {
            "deadline": forms.DateInput(
                format="%Y-%m-%d", attrs={"type": "date"}
            ),
        }

    def clean_deadline(self):
        deadline = self.cleaned_data["deadline"]
        if "deadline" in self.changed_data and deadline < timezone.localdate():
            raise ValidationError("Deadline cannot be in the past")
        return deadline


class WorkerCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = Worker
        fields = UserCreationForm.Meta.fields + (
            "first_name",
            "last_name",
            "email",
            "position",
        )


class WorkerUpdateForm(forms.ModelForm):
    class Meta:
        model = Worker
        fields = ("first_name", "last_name", "email", "position")


class SearchForm(forms.Form):
    search = forms.CharField(required=False)


class TaskFilterForm(SearchForm):
    status = forms.ChoiceField(
        required=False,
        choices=(
            ("", "All"),
            ("active", "Active"),
            ("completed", "Completed"),
        ),
    )
    priority = forms.ChoiceField(
        required=False,
        choices=[("", "All"), *Task.Priority.choices],
    )
    task_type = forms.ModelChoiceField(
        required=False,
        queryset=TaskType.objects.all(),
        empty_label="All",
    )
