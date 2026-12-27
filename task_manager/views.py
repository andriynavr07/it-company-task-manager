from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import generic
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db.models import ProtectedError

from task_manager.forms import TaskForm
from task_manager.models import Position, Task, TaskType, Worker


@login_required
def index(request):
    active_tasks = Task.objects.filter(is_completed=False)
    context = {
        "num_workers": Worker.objects.count(),
        "num_active": active_tasks.count(),
        "num_completed": Task.objects.filter(is_completed=True).count(),
        "num_overdue": active_tasks.filter(
            deadline__lt=timezone.localdate()).count(),
        "my_tasks": request.user.tasks.filter(is_completed=False),
    }
    return render(request, "task_manager/index.html", context=context)


class TaskListView(LoginRequiredMixin, generic.ListView):
    model = Task
    queryset = Task.objects.select_related("task_type")


class TaskDetailView(LoginRequiredMixin, generic.DetailView):
    model = Task
    queryset = Task.objects.select_related("task_type").prefetch_related(
        "assignees__position"
    )


class TaskCreateView(LoginRequiredMixin, generic.CreateView):
    model = Task
    form_class = TaskForm
    success_url = reverse_lazy("task_manager:task-list")


class TaskUpdateView(LoginRequiredMixin, generic.UpdateView):
    model = Task
    form_class = TaskForm

    def get_success_url(self):
        return reverse("task_manager:task-detail", args=[self.object.pk])


class TaskDeleteView(LoginRequiredMixin, generic.DeleteView):
    model = Task
    success_url = reverse_lazy("task_manager:task-list")


@login_required
@require_POST
def toggle_task_status(request, pk):
    task = get_object_or_404(Task, pk=pk)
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


class PositionListView(LoginRequiredMixin, generic.ListView):
    model = Position


class PositionCreateView(LoginRequiredMixin, generic.CreateView):
    model = Position
    fields = ("name",)
    template_name = "task_manager/simple_form.html"
    extra_context = {"title": "Create position"}
    success_url = reverse_lazy("task_manager:position-list")


class PositionUpdateView(LoginRequiredMixin, generic.UpdateView):
    model = Position
    fields = ("name",)
    template_name = "task_manager/simple_form.html"
    extra_context = {"title": "Update position"}
    success_url = reverse_lazy("task_manager:position-list")


class PositionDeleteView(LoginRequiredMixin, generic.DeleteView):
    model = Position
    template_name = "task_manager/simple_confirm_delete.html"
    success_url = reverse_lazy("task_manager:position-list")


class TaskTypeListView(LoginRequiredMixin, generic.ListView):
    model = TaskType


class TaskTypeCreateView(LoginRequiredMixin, generic.CreateView):
    model = TaskType
    fields = ("name",)
    template_name = "task_manager/simple_form.html"
    extra_context = {"title": "Create task type"}
    success_url = reverse_lazy("task_manager:task-type-list")


class TaskTypeUpdateView(LoginRequiredMixin, generic.UpdateView):
    model = TaskType
    fields = ("name",)
    template_name = "task_manager/simple_form.html"
    extra_context = {"title": "Update task type"}
    success_url = reverse_lazy("task_manager:task-type-list")


class TaskTypeDeleteView(LoginRequiredMixin, generic.DeleteView):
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
