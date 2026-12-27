from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import generic
from django.views.decorators.http import require_POST

from task_manager.forms import (
    SearchForm,
    TaskFilterForm,
    TaskForm,
    WorkerCreationForm,
    WorkerUpdateForm,
)
from task_manager.models import Position, Task, TaskType, Worker


@login_required
def index(request):
    today = timezone.localdate()
    last_day = today + timedelta(days=13)
    active_tasks = Task.objects.filter(is_completed=False)
    upcoming_tasks = active_tasks.filter(deadline__range=(today, last_day))
    days = [
        {
            "date": day,
            "tasks": [task for task in upcoming_tasks if task.deadline == day],
        }
        for day in (today + timedelta(days=number) for number in range(14))
    ]
    overdue_tasks = active_tasks.filter(deadline__lt=today)
    context = {
        "num_workers": Worker.objects.count(),
        "num_active": active_tasks.count(),
        "num_completed": Task.objects.filter(is_completed=True).count(),
        "num_overdue": overdue_tasks.count(),
        "overdue_tasks": overdue_tasks,
        "days": days,
        "my_tasks": request.user.tasks.filter(is_completed=False)
        .select_related("task_type")
        .prefetch_related("assignees"),
    }
    return render(request, "task_manager/index.html", context=context)


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff


class SearchMixin:
    paginate_by = 5
    search_form_class = SearchForm
    search_field = "name"

    def get_queryset(self):
        self.search_form = self.search_form_class(self.request.GET)
        queryset = super().get_queryset()
        if self.search_form.is_valid():
            return self.filter_queryset(
                queryset, self.search_form.cleaned_data
            )
        return queryset

    def filter_queryset(self, queryset, data):
        lookup = f"{self.search_field}__icontains"
        return queryset.filter(**{lookup: data["search"]})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_form"] = self.search_form
        return context


class TaskListView(LoginRequiredMixin, SearchMixin, generic.ListView):
    model = Task
    queryset = (
        Task.objects.select_related("task_type")
        .prefetch_related("assignees")
        .order_by("deadline", "pk")
    )
    search_form_class = TaskFilterForm

    def filter_queryset(self, queryset, data):
        queryset = super().filter_queryset(queryset, data)
        if data["status"]:
            queryset = queryset.filter(
                is_completed=data["status"] == "completed"
            )
        if data["priority"]:
            queryset = queryset.filter(priority=data["priority"])
        if data["task_type"]:
            queryset = queryset.filter(task_type=data["task_type"])
        return queryset


class TaskDetailView(LoginRequiredMixin, generic.DetailView):
    model = Task
    queryset = Task.objects.select_related("task_type").prefetch_related(
        "assignees__position"
    )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_change"] = self.object.can_be_changed_by(
            self.request.user
        )
        return context


class TaskCreateView(LoginRequiredMixin, generic.CreateView):
    model = Task
    form_class = TaskForm
    success_url = reverse_lazy("task_manager:task-list")


class TaskUpdateView(
    LoginRequiredMixin, UserPassesTestMixin, generic.UpdateView
):
    model = Task
    form_class = TaskForm

    def test_func(self):
        return self.get_object().can_be_changed_by(self.request.user)

    def get_success_url(self):
        return reverse("task_manager:task-detail", args=[self.object.pk])


class TaskDeleteView(StaffRequiredMixin, generic.DeleteView):
    model = Task
    success_url = reverse_lazy("task_manager:task-list")


@login_required
@require_POST
def toggle_task_status(request, pk):
    task = get_object_or_404(Task, pk=pk)
    if not task.can_be_changed_by(request.user):
        raise PermissionDenied
    task.is_completed = not task.is_completed
    task.save()
    return redirect("task_manager:task-detail", pk=pk)


@login_required
@require_POST
def toggle_task_assign(request, pk):
    task = get_object_or_404(Task, pk=pk)
    if request.user in task.assignees.all():
        task.assignees.remove(request.user)
    else:
        task.assignees.add(request.user)
    return redirect("task_manager:task-detail", pk=pk)


class PositionListView(LoginRequiredMixin, SearchMixin, generic.ListView):
    model = Position


class PositionCreateView(StaffRequiredMixin, generic.CreateView):
    model = Position
    fields = ("name",)
    template_name = "task_manager/simple_form.html"
    extra_context = {"title": "Create position"}
    success_url = reverse_lazy("task_manager:position-list")


class PositionUpdateView(StaffRequiredMixin, generic.UpdateView):
    model = Position
    fields = ("name",)
    template_name = "task_manager/simple_form.html"
    extra_context = {"title": "Update position"}
    success_url = reverse_lazy("task_manager:position-list")


class PositionDeleteView(StaffRequiredMixin, generic.DeleteView):
    model = Position
    template_name = "task_manager/simple_confirm_delete.html"
    success_url = reverse_lazy("task_manager:position-list")


class TaskTypeListView(LoginRequiredMixin, SearchMixin, generic.ListView):
    model = TaskType


class TaskTypeCreateView(StaffRequiredMixin, generic.CreateView):
    model = TaskType
    fields = ("name",)
    template_name = "task_manager/simple_form.html"
    extra_context = {"title": "Create task type"}
    success_url = reverse_lazy("task_manager:task-type-list")


class TaskTypeUpdateView(StaffRequiredMixin, generic.UpdateView):
    model = TaskType
    fields = ("name",)
    template_name = "task_manager/simple_form.html"
    extra_context = {"title": "Update task type"}
    success_url = reverse_lazy("task_manager:task-type-list")


class TaskTypeDeleteView(StaffRequiredMixin, generic.DeleteView):
    model = TaskType
    template_name = "task_manager/simple_confirm_delete.html"
    success_url = reverse_lazy("task_manager:task-type-list")

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request, "This type is used by tasks and can't be deleted"
            )
            return redirect(self.success_url)


class WorkerListView(LoginRequiredMixin, SearchMixin, generic.ListView):
    model = Worker
    queryset = Worker.objects.select_related("position")
    search_field = "username"


class WorkerDetailView(LoginRequiredMixin, generic.DetailView):
    model = Worker
    queryset = Worker.objects.select_related("position")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tasks = self.object.tasks.select_related(
            "task_type"
        ).prefetch_related("assignees")
        context["active_tasks"] = tasks.filter(is_completed=False)
        context["completed_tasks"] = tasks.filter(is_completed=True)
        return context


class WorkerCreateView(StaffRequiredMixin, generic.CreateView):
    model = Worker
    form_class = WorkerCreationForm
    template_name = "task_manager/simple_form.html"
    extra_context = {"title": "Create worker"}
    success_url = reverse_lazy("task_manager:worker-list")


class WorkerUpdateView(StaffRequiredMixin, generic.UpdateView):
    model = Worker
    form_class = WorkerUpdateForm
    template_name = "task_manager/simple_form.html"
    extra_context = {"title": "Update worker"}

    def test_func(self):
        is_own_page = self.request.user.pk == self.kwargs["pk"]
        return super().test_func() or is_own_page

    def get_success_url(self):
        return reverse("task_manager:worker-detail", args=[self.object.pk])


class WorkerDeleteView(StaffRequiredMixin, generic.DeleteView):
    model = Worker
    template_name = "task_manager/simple_confirm_delete.html"
    success_url = reverse_lazy("task_manager:worker-list")

    def test_func(self):
        is_own_page = self.request.user.pk == self.kwargs["pk"]
        return super().test_func() and not is_own_page
