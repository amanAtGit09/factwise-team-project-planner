
import json

from django.test import TestCase

from planner.user_service import UserService


class UserServiceTests(TestCase):

    def setUp(self):
        self.service = UserService()

    def test_create_and_describe_user(self):
        response = self.service.create_user(json.dumps({
            "name": "aman",
            "display_name": "Aman Singh"
        }))

        user_id = json.loads(response)["id"]

        result = json.loads(
            self.service.describe_user(json.dumps({"id": user_id}))
        )

        self.assertEqual(result["name"], "aman")
        self.assertEqual(result["description"], None)

    def test_list_users(self):
        self.service.create_user(json.dumps({
            "name": "aman",
            "display_name": "Aman"
        }))

        users = json.loads(self.service.list_users())

        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["name"], "aman")

    def test_update_display_name(self):
        response = self.service.create_user(json.dumps({
            "name": "aman",
            "display_name": "Aman"
        }))

        user_id = json.loads(response)["id"]

        self.service.update_user(json.dumps({
            "id": user_id,
            "user": {
                "display_name": "Aman Singh"
            }
        }))

        result = json.loads(
            self.service.describe_user(json.dumps({"id": user_id}))
        )

        self.assertEqual(result["name"], "aman")

    def test_duplicate_username(self):
        payload = json.dumps({
            "name": "aman",
            "display_name": "Aman"
        })

        self.service.create_user(payload)

        with self.assertRaises(ValueError):
            self.service.create_user(payload)

    def test_username_cannot_be_updated(self):
        response = self.service.create_user(json.dumps({
            "name": "aman",
            "display_name": "Aman"
        }))

        user_id = json.loads(response)["id"]

        with self.assertRaises(ValueError):
            self.service.update_user(json.dumps({
                "id": user_id,
                "user": {"name": "new_name"}
            }))
