
import json
from uuid import UUID

from django.db import IntegrityError, transaction

from user_base import UserBase
from .models import User, TeamMembership


class UserService(UserBase):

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
    def _get_user(user_id):
        try:
            user_uuid = UUID(str(user_id))
            return User.objects.get(id=user_uuid)
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Invalid user ID")
        except User.DoesNotExist:
            raise ValueError("User does not exist")

    @staticmethod
    def _format_time(value):
        return value.isoformat()

    def create_user(self, request: str) -> str:
        data = self._parse_request(request)

        name = self._required_string(data, "name", 64)
        display_name = self._required_string(data, "display_name", 64)

        try:
            user = User.objects.create(
                name=name,
                display_name=display_name
            )
        except IntegrityError:
            raise ValueError("A user with this name already exists")

        return json.dumps({"id": str(user.id)})

    def list_users(self) -> str:
        users = User.objects.all().order_by("creation_time", "id")

        result = [
            {
                "name": user.name,
                "display_name": user.display_name,
                "creation_time": self._format_time(user.creation_time)
            }
            for user in users
        ]

        return json.dumps(result)

    def describe_user(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("User ID is required")

        user = self._get_user(data["id"])

        result = {
            "name": user.name,
            "description": user.description,
            "creation_time": self._format_time(user.creation_time)
        }

        return json.dumps(result)

    def update_user(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("User ID is required")

        user = self._get_user(data["id"])

        updates = data.get("user")

        if not isinstance(updates, dict):
            raise ValueError("'user' must contain a JSON object")

        # The original username cannot be changed.
        if "name" in updates and updates["name"] != user.name:
            raise ValueError("Username cannot be updated")

        if "display_name" in updates:
            user.display_name = self._required_string(
                updates, "display_name", 128
            )
            user.save(update_fields=["display_name"])

        return json.dumps({"message": "User updated successfully"})

    def get_user_teams(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("User ID is required")

        user = self._get_user(data["id"])

        memberships = (
            TeamMembership.objects
            .filter(user=user)
            .select_related("team")
            .order_by("creation_time")
        )

        result = [
            {
                "name": membership.team.name,
                "description": membership.team.description,
                "creation_time": self._format_time(
                    membership.creation_time
                )
            }
            for membership in memberships
        ]

        return json.dumps(result)
