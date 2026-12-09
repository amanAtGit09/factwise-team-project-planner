
import json

from django.test import TestCase

from planner.models import TeamMembership
from planner.team_service import TeamService
from planner.user_service import UserService


class TeamServiceTests(TestCase):

    def setUp(self):
        self.team_service = TeamService()
        self.user_service = UserService()

        self.admin_id = self.create_user("admin", "Admin")
        self.user1_id = self.create_user("user1", "User One")
        self.user2_id = self.create_user("user2", "User Two")

    def create_user(self, name, display_name):
        response = self.user_service.create_user(json.dumps({
            "name": name,
            "display_name": display_name
        }))
        return json.loads(response)["id"]

    def create_team(self):
        response = self.team_service.create_team(json.dumps({
            "name": "Development",
            "description": "Development team",
            "admin": self.admin_id
        }))
        return json.loads(response)["id"]

    def test_create_team_and_auto_add_admin(self):
        team_id = self.create_team()

        members = json.loads(
            self.team_service.list_team_users(
                json.dumps({"id": team_id})
            )
        )

        self.assertEqual(len(members), 1)
        self.assertEqual(members[0]["id"], self.admin_id)

    def test_list_and_describe_team(self):
        team_id = self.create_team()

        teams = json.loads(self.team_service.list_teams())

        self.assertEqual(len(teams), 1)
        self.assertEqual(teams[0]["name"], "Development")
        self.assertEqual(teams[0]["admin"], self.admin_id)

        details = json.loads(
            self.team_service.describe_team(
                json.dumps({"id": team_id})
            )
        )

        self.assertEqual(details["name"], "Development")
        self.assertIsNotNone(details["creation_time"])

    def test_add_users_to_team(self):
        team_id = self.create_team()

        self.team_service.add_users_to_team(json.dumps({
            "id": team_id,
            "users": [self.user1_id, self.user2_id]
        }))

        members = json.loads(
            self.team_service.list_team_users(
                json.dumps({"id": team_id})
            )
        )

        self.assertEqual(len(members), 3)

    def test_duplicate_membership_is_not_created(self):
        team_id = self.create_team()

        payload = json.dumps({
            "id": team_id,
            "users": [self.user1_id, self.user1_id]
        })

        self.team_service.add_users_to_team(payload)
        self.team_service.add_users_to_team(payload)

        count = TeamMembership.objects.filter(
            team_id=team_id,
            user_id=self.user1_id
        ).count()

        self.assertEqual(count, 1)

    def test_remove_users_from_team(self):
        team_id = self.create_team()

        self.team_service.add_users_to_team(json.dumps({
            "id": team_id,
            "users": [self.user1_id]
        }))

        self.team_service.remove_users_from_team(json.dumps({
            "id": team_id,
            "users": [self.user1_id]
        }))

        members = json.loads(
            self.team_service.list_team_users(
                json.dumps({"id": team_id})
            )
        )

        self.assertEqual(len(members), 1)
        self.assertEqual(members[0]["id"], self.admin_id)

    def test_cannot_remove_current_admin(self):
        team_id = self.create_team()

        with self.assertRaises(ValueError):
            self.team_service.remove_users_from_team(json.dumps({
                "id": team_id,
                "users": [self.admin_id]
            }))

    def test_update_team_and_change_admin(self):
        team_id = self.create_team()

        self.team_service.update_team(json.dumps({
            "id": team_id,
            "team": {
                "name": "Backend",
                "description": "Backend engineering",
                "admin": self.user1_id
            }
        }))

        details = json.loads(
            self.team_service.describe_team(
                json.dumps({"id": team_id})
            )
        )

        self.assertEqual(details["name"], "Backend")
        self.assertEqual(details["admin"], self.user1_id)

        self.assertTrue(
            TeamMembership.objects.filter(
                team_id=team_id,
                user_id=self.user1_id
            ).exists()
        )

    def test_cannot_add_more_than_50_users(self):
        team_id = self.create_team()

        with self.assertRaises(ValueError):
            self.team_service.add_users_to_team(json.dumps({
                "id": team_id,
                "users": [self.user1_id] * 51
            }))

    def test_duplicate_team_name(self):
        self.create_team()

        with self.assertRaises(ValueError):
            self.team_service.create_team(json.dumps({
                "name": "Development",
                "description": "Another team",
                "admin": self.user1_id
            }))