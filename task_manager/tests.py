from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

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
