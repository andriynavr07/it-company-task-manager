from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import generic
from django.views.decorators.http import require_POST

from task_manager.forms import TaskForm
from task_manager.models import Task, Worker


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
