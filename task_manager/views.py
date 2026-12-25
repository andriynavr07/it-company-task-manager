from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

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
