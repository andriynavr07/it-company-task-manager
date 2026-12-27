from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from task_manager.forms import TaskForm
from task_manager.models import Position, Task, TaskType

INDEX_URL = reverse("task_manager:index")


class IndexTests(TestCase):
    def test_login_required(self):
        response = self.client.get(INDEX_URL)
        self.assertRedirects(response, f"{reverse('login')}?next={INDEX_URL}")

    def test_index_for_logged_in_user(self):
        user = get_user_model().objects.create_user(username="test")
        self.client.force_login(user)
        response = self.client.get(INDEX_URL)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "task_manager/index.html")


class TaskTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="test")
        self.client.force_login(self.user)
        self.task_type = TaskType.objects.create(name="Bug")
        self.task = Task.objects.create(
            name="Fix login",
            description="Test",
            deadline=timezone.localdate(),
            task_type=self.task_type,
        )

    def get_form_data(self, deadline):
        return {
            "name": "New task",
            "description": "Test",
            "deadline": deadline,
            "priority": Task.Priority.HIGH,
            "task_type": self.task_type.pk,
            "assignees": [self.user.pk],
        }

    def test_list_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("task_manager:task-list"))
        self.assertEqual(response.status_code, 302)

    def test_list_shows_task(self):
        response = self.client.get(reverse("task_manager:task-list"))
        self.assertContains(response, "Fix login")

    def test_create_task(self):
        self.client.post(
            reverse("task_manager:task-create"),
            self.get_form_data(timezone.localdate()),
        )
        task = Task.objects.get(name="New task")
        self.assertIn(self.user, task.assignees.all())

    def test_deadline_in_past_is_not_allowed(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        form = TaskForm(data=self.get_form_data(yesterday))
        self.assertFalse(form.is_valid())
        self.assertIn("deadline", form.errors)

    def test_toggle_status(self):
        url = reverse("task_manager:task-toggle-status", args=[self.task.pk])
        self.client.post(url)
        self.task.refresh_from_db()
        self.assertTrue(self.task.is_completed)

    def test_toggle_assign(self):
        url = reverse("task_manager:task-toggle-assign", args=[self.task.pk])
        self.client.post(url)
        self.assertIn(self.user, self.task.assignees.all())
        self.client.post(url)
        self.assertNotIn(self.user, self.task.assignees.all())


class PositionAndTaskTypeTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="test")
        self.client.force_login(self.user)
        self.task_type = TaskType.objects.create(name="Bug")

    def test_lists_require_login(self):
        self.client.logout()
        for name in ("position-list", "task-type-list"):
            response = self.client.get(reverse(f"task_manager:{name}"))
            self.assertEqual(response.status_code, 302)

    def test_create_position(self):
        self.client.post(
            reverse("task_manager:position-create"), {"name": "Developer"}
        )
        self.assertTrue(Position.objects.filter(name="Developer").exists())

    def test_delete_unused_task_type(self):
        self.client.post(
            reverse("task_manager:task-type-delete", args=[self.task_type.pk])
        )
        self.assertFalse(TaskType.objects.exists())

    def test_used_task_type_is_not_deleted(self):
        Task.objects.create(
            name="Fix login",
            description="Test",
            deadline=timezone.localdate(),
            task_type=self.task_type,
        )
        response = self.client.post(
            reverse("task_manager:task-type-delete", args=[self.task_type.pk]),
            follow=True,
        )
        self.assertTrue(TaskType.objects.exists())
        self.assertContains(response, "used by tasks")
