
import json
from uuid import UUID

from django.db import IntegrityError, transaction

from team_base import TeamBase
from .models import Team, User, TeamMembership


class TeamService(TeamBase):

    @staticmethod
    def _parse_request(request):
        try:
            data = json.loads(request)
        except (json.JSONDecodeError, TypeError):
            raise ValueError("Request must be a valid JSON string")

        if not isinstance(data, dict):
            raise ValueError("Request must contain a JSON object")

        return data

    @staticmethod
    def _required_string(data, field, max_length):
        value = data.get(field)

        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} must be a non-empty string")

        value = value.strip()

        if len(value) > max_length:
            raise ValueError(
                f"{field} cannot exceed {max_length} characters"
            )

        return value

    @staticmethod
    def _get_team(team_id):
        try:
            team_uuid = UUID(str(team_id))
            return Team.objects.get(id=team_uuid)
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Invalid team ID")
        except Team.DoesNotExist:
            raise ValueError("Team does not exist")

    @staticmethod
    def _get_user(user_id):
        try:
            user_uuid = UUID(str(user_id))
            return User.objects.get(id=user_uuid)
        except (ValueError, TypeError, AttributeError):
            raise ValueError(f"Invalid user ID: {user_id}")
        except User.DoesNotExist:
            raise ValueError(f"User does not exist: {user_id}")

    @staticmethod
    def _format_team(team):
        return {
            "name": team.name,
            "description": team.description,
            "creation_time": team.creation_time.isoformat(),
            "admin": str(team.admin_id)
        }

    def create_team(self, request: str) -> str:
        data = self._parse_request(request)

        name = self._required_string(data, "name", 64)
        description = self._required_string(data, "description", 128)

        if "admin" not in data:
            raise ValueError("Team admin is required")

        admin = self._get_user(data["admin"])

        try:
            with transaction.atomic():
                team = Team.objects.create(
                    name=name,
                    description=description,
                    admin=admin
                )

                TeamMembership.objects.create(
                    team=team,
                    user=admin
                )

        except IntegrityError:
            raise ValueError("A team with this name already exists")

        return json.dumps({"id": str(team.id)})

    def list_teams(self) -> str:
        teams = (
            Team.objects
            .select_related("admin")
            .order_by("creation_time", "id")
        )

        result = [self._format_team(team) for team in teams]

        return json.dumps(result)

    def describe_team(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("Team ID is required")

        team = self._get_team(data["id"])

        return json.dumps(self._format_team(team))

    def update_team(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("Team ID is required")

        updates = data.get("team")

        if not isinstance(updates, dict):
            raise ValueError("'team' must contain a JSON object")

        team = self._get_team(data["id"])

        allowed_fields = {"name", "description", "admin"}
        invalid_fields = set(updates) - allowed_fields

        if invalid_fields:
            raise ValueError(
                f"Invalid team fields: {', '.join(invalid_fields)}"
            )

        try:
            with transaction.atomic():
                if "name" in updates:
                    team.name = self._required_string(
                        updates, "name", 64
                    )

                if "description" in updates:
                    team.description = self._required_string(
                        updates, "description", 128
                    )

                if "admin" in updates:
                    new_admin = self._get_user(updates["admin"])
                    team.admin = new_admin

                    # Ensure the new admin is a team member.
                    TeamMembership.objects.get_or_create(
                        team=team,
                        user=new_admin
                    )

                if updates:
                    team.save()

        except IntegrityError:
            raise ValueError("A team with this name already exists")

        return json.dumps({"message": "Team updated successfully"})

    def add_users_to_team(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("Team ID is required")

        team = self._get_team(data["id"])
        user_ids = data.get("users")

        if not isinstance(user_ids, list):
            raise ValueError("'users' must be a list")

        if len(user_ids) > 50:
            raise ValueError("Cannot add more than 50 users at once")

        # Resolve and validate every user before modifying the database.
        users = [self._get_user(user_id) for user_id in user_ids]

        with transaction.atomic():
            for user in users:
                TeamMembership.objects.get_or_create(
                    team=team,
                    user=user
                )

        return json.dumps({"message": "Users added successfully"})

    def remove_users_from_team(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("Team ID is required")

        team = self._get_team(data["id"])
        user_ids = data.get("users")

        if not isinstance(user_ids, list):
            raise ValueError("'users' must be a list")

        if len(user_ids) > 50:
            raise ValueError("Cannot remove more than 50 users at once")

        users = [self._get_user(user_id) for user_id in user_ids]

        if any(user.id == team.admin_id for user in users):
            raise ValueError(
                "Transfer team admin role before removing the current admin"
            )

        with transaction.atomic():
            TeamMembership.objects.filter(
                team=team,
                user__in=users
            ).delete()

        return json.dumps({"message": "Users removed successfully"})

    def list_team_users(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("Team ID is required")

        team = self._get_team(data["id"])

        memberships = (
            TeamMembership.objects
            .filter(team=team)
            .select_related("user")
            .order_by("creation_time", "user__name")
        )

        result = [
            {
                "id": str(membership.user.id),
                "name": membership.user.name,
                "display_name": membership.user.display_name
            }
            for membership in memberships
        ]

        return json.dumps(result)
