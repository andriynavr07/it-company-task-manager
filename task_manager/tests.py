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

    def test_assignee_can_update_task(self):
        self.task.assignees.add(self.user)
        self.client.post(
            reverse("task_manager:task-update", args=[self.task.pk]),
            self.get_form_data(timezone.localdate()),
        )
        self.task.refresh_from_db()
        self.assertEqual(self.task.name, "New task")

    def test_deadline_rule_when_editing(self):
        today = timezone.localdate()
        self.task.deadline = today - timedelta(days=2)
        self.task.save()
        for days, is_valid in ((2, True), (1, False), (0, True)):
            form = TaskForm(
                data=self.get_form_data(today - timedelta(days=days)),
                instance=self.task,
            )
            self.assertEqual(form.is_valid(), is_valid)

    def test_other_user_cannot_change_task(self):
        for name in ("task-update", "task-delete", "task-toggle-status"):
            response = self.client.post(
                reverse(f"task_manager:{name}", args=[self.task.pk]),
                self.get_form_data(timezone.localdate()),
            )
            self.assertEqual(response.status_code, 403)
        self.task.refresh_from_db()
        self.assertEqual(self.task.name, "Fix login")
        self.assertFalse(self.task.is_completed)

    def test_only_staff_can_delete_task(self):
        url = reverse("task_manager:task-delete", args=[self.task.pk])
        self.task.assignees.add(self.user)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.user.is_staff = True
        self.user.save()
        self.client.post(url)
        self.assertFalse(Task.objects.exists())

    def test_toggle_status(self):
        self.task.assignees.add(self.user)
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
        self.user = get_user_model().objects.create_user(
            username="test", is_staff=True
        )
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

    def test_regular_worker_cannot_manage(self):
        worker = get_user_model().objects.create_user(username="regular")
        self.client.force_login(worker)
        position = Position.objects.create(name="Developer")
        for name, pk in (
            ("position", position.pk),
            ("task-type", self.task_type.pk),
        ):
            urls = [
                reverse(f"task_manager:{name}-create"),
                reverse(f"task_manager:{name}-update", args=[pk]),
                reverse(f"task_manager:{name}-delete", args=[pk]),
            ]
            for url in urls:
                response = self.client.post(url, {"name": "New"})
                self.assertEqual(response.status_code, 403)


class WorkerTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="test", is_staff=True
        )
        self.client.force_login(self.user)
        self.position = Position.objects.create(name="Developer")

    def test_list_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("task_manager:worker-list"))
        self.assertEqual(response.status_code, 302)

    def test_create_worker(self):
        password = "Strong-pass-123"
        self.client.post(
            reverse("task_manager:worker-create"),
            {
                "username": "new_worker",
                "password1": password,
                "password2": password,
                "first_name": "Ann",
                "last_name": "Smith",
                "email": "ann@example.com",
                "position": self.position.pk,
            },
        )
        worker = get_user_model().objects.get(username="new_worker")
        self.assertEqual(worker.position, self.position)
        self.assertTrue(worker.check_password(password))

    def test_detail_separates_tasks(self):
        task_type = TaskType.objects.create(name="Bug")
        for name, is_completed in (("Active", False), ("Done", True)):
            task = Task.objects.create(
                name=name,
                description="Test",
                deadline=timezone.localdate(),
                is_completed=is_completed,
                task_type=task_type,
            )
            task.assignees.add(self.user)
        response = self.client.get(
            reverse("task_manager:worker-detail", args=[self.user.pk])
        )
        active = [task.name for task in response.context["active_tasks"]]
        completed = [task.name for task in response.context["completed_tasks"]]
        self.assertEqual(active, ["Active"])
        self.assertEqual(completed, ["Done"])

    def test_regular_worker_cannot_delete_others(self):
        worker = get_user_model().objects.create_user(username="regular")
        self.client.force_login(worker)
        response = self.client.post(
            reverse("task_manager:worker-delete", args=[self.user.pk])
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(get_user_model().objects.count(), 2)

    def test_worker_can_update_only_own_page(self):
        worker = get_user_model().objects.create_user(username="regular")
        self.client.force_login(worker)
        for user, status_code in ((worker, 200), (self.user, 403)):
            response = self.client.get(
                reverse("task_manager:worker-update", args=[user.pk])
            )
            self.assertEqual(response.status_code, status_code)


class SearchTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="test")
        self.client.force_login(self.user)
        self.bug = TaskType.objects.create(name="Bug")
        self.feature = TaskType.objects.create(name="Feature")
        self.create_task("Fix login", task_type=self.bug)
        self.create_task("Fix logout", task_type=self.bug, is_completed=True)
        self.create_task(
            "Add search",
            task_type=self.feature,
            priority=Task.Priority.URGENT,
        )

    def create_task(self, name, **kwargs):
        return Task.objects.create(
            name=name,
            description="Test",
            deadline=timezone.localdate(),
            **kwargs,
        )

    def get_task_names(self, **params):
        response = self.client.get(reverse("task_manager:task-list"), params)
        return [task.name for task in response.context["task_list"]]

    def test_search_by_name(self):
        self.assertEqual(
            self.get_task_names(search="FIX"), ["Fix login", "Fix logout"]
        )

    def test_filters(self):
        self.assertEqual(
            self.get_task_names(status="completed"), ["Fix logout"]
        )
        self.assertEqual(
            self.get_task_names(priority="urgent"), ["Add search"]
        )
        self.assertEqual(
            self.get_task_names(task_type=self.feature.pk), ["Add search"]
        )
        self.assertEqual(
            self.get_task_names(search="fix", status="active"), ["Fix login"]
        )

    def test_search_worker_by_username(self):
        get_user_model().objects.create_user(username="ann")
        response = self.client.get(
            reverse("task_manager:worker-list"), {"search": "an"}
        )
        names = [worker.username for worker in response.context["worker_list"]]
        self.assertEqual(names, ["ann"])

    def test_pagination_keeps_search(self):
        for number in range(5):
            self.create_task(f"Fix {number}", task_type=self.bug)
        response = self.client.get(
            reverse("task_manager:task-list"), {"search": "fix"}
        )
        self.assertEqual(len(response.context["task_list"]), 5)
        self.assertContains(response, "?search=fix&amp;page=2")


class DashboardTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="test")
        self.client.force_login(self.user)
        self.today = timezone.localdate()
        self.task_type = TaskType.objects.create(name="Bug")

    def create_task(self, days, is_completed=False):
        return Task.objects.create(
            name="Test task",
            description="Test",
            deadline=self.today + timedelta(days=days),
            is_completed=is_completed,
            task_type=self.task_type,
        )

    def test_is_overdue(self):
        self.assertTrue(self.create_task(days=-1).is_overdue)
        self.assertFalse(self.create_task(days=0).is_overdue)
        self.assertFalse(
            self.create_task(days=-1, is_completed=True).is_overdue
        )

    def test_tasks_are_grouped_by_deadline(self):
        late = self.create_task(days=-1)
        soon = self.create_task(days=2)
        self.create_task(days=14)
        response = self.client.get(INDEX_URL)
        days = response.context["days"]
        self.assertEqual(len(days), 14)
        self.assertEqual(days[2]["tasks"], [soon])
        self.assertEqual(sum(len(day["tasks"]) for day in days), 1)
        self.assertEqual(list(response.context["overdue_tasks"]), [late])
