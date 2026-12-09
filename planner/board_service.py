
import json
import re
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from project_board_base import ProjectBoardBase
from .models import ProjectBoard, Task, Team, TeamMembership, User


class BoardService(ProjectBoardBase):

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
    def _get_object(model, object_id, label):
        try:
            object_uuid = UUID(str(object_id))
            return model.objects.get(id=object_uuid)
        except (ValueError, TypeError, AttributeError):
            raise ValueError(f"Invalid {label} ID")
        except model.DoesNotExist:
            raise ValueError(f"{label} does not exist")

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
    def _get_creation_time(data):
        value = data.get("creation_time")

        if value is None:
            return timezone.now()

        if not isinstance(value, str):
            raise ValueError("creation_time must be an ISO datetime string")

        parsed = parse_datetime(value)

        if parsed is None:
            raise ValueError("Invalid creation_time format")

        if timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed)

        return parsed

    def create_board(self, request: str) -> str:
        data = self._parse_request(request)

        name = self._required_string(data, "name", 64)
        description = self._required_string(data, "description", 128)

        if "team_id" not in data:
            raise ValueError("team_id is required")

        team = self._get_object(Team, data["team_id"], "Team")
        creation_time = self._get_creation_time(data)

        try:
            board = ProjectBoard.objects.create(
                name=name,
                description=description,
                team=team,
                creation_time=creation_time
            )
        except IntegrityError:
            raise ValueError("A board with this name already exists for the team")

        return json.dumps({"id": str(board.id)})

    def close_board(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("Board ID is required")

        with transaction.atomic():
            board = self._get_object(
                ProjectBoard, data["id"], "Board"
            )

            if board.status == ProjectBoard.Status.CLOSED:
                raise ValueError("Board is already closed")

            incomplete_tasks = board.tasks.exclude(
                status=Task.Status.COMPLETE
            )

            if incomplete_tasks.exists():
                raise ValueError(
                    "Cannot close board while incomplete tasks exist"
                )

            board.status = ProjectBoard.Status.CLOSED
            board.end_time = timezone.now()
            board.save(update_fields=["status", "end_time"])

        return json.dumps({"message": "Board closed successfully"})

    def add_task(self, request: str) -> str:
        data = self._parse_request(request)

        title = self._required_string(data, "title", 64)
        description = self._required_string(data, "description", 128)

        # board_id is an additional required field because the
        # supplied assignment request does not identify the board.
        if "board_id" not in data:
            raise ValueError("board_id is required")

        if "user_id" not in data:
            raise ValueError("user_id is required")

        board = self._get_object(
            ProjectBoard, data["board_id"], "Board"
        )
        user = self._get_object(User, data["user_id"], "User")

        if board.status != ProjectBoard.Status.OPEN:
            raise ValueError("Tasks can only be added to open boards")

        if not TeamMembership.objects.filter(
            team=board.team,
            user=user
        ).exists():
            raise ValueError("Assigned user is not a member of this team")

        creation_time = self._get_creation_time(data)

        try:
            task = Task.objects.create(
                board=board,
                user=user,
                title=title,
                description=description,
                creation_time=creation_time
            )
        except IntegrityError:
            raise ValueError("A task with this title already exists on the board")

        return json.dumps({"id": str(task.id)})

    def update_task_status(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("Task ID is required")

        status = data.get("status")

        valid_statuses = [
            Task.Status.OPEN,
            Task.Status.IN_PROGRESS,
            Task.Status.COMPLETE
        ]

        if status not in valid_statuses:
            raise ValueError("Invalid task status")

        with transaction.atomic():
            task = self._get_object(Task, data["id"], "Task")

            if task.board.status == ProjectBoard.Status.CLOSED:
                raise ValueError("Cannot update tasks on a closed board")

            task.status = status

            if status == Task.Status.COMPLETE:
                task.end_time = timezone.now()
            else:
                task.end_time = None

            task.save(update_fields=["status", "end_time"])

        return json.dumps({"message": "Task status updated successfully"})

    def list_boards(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("Team ID is required")

        team = self._get_object(Team, data["id"], "Team")

        boards = (
            ProjectBoard.objects
            .filter(team=team, status=ProjectBoard.Status.OPEN)
            .order_by("creation_time", "id")
        )

        result = [
            {
                "id": str(board.id),
                "name": board.name
            }
            for board in boards
        ]

        return json.dumps(result)

    def export_board(self, request: str) -> str:
        data = self._parse_request(request)

        if "id" not in data:
            raise ValueError("Board ID is required")

        board = self._get_object(
            ProjectBoard, data["id"], "Board"
        )

        tasks = (
            board.tasks
            .select_related("user")
            .order_by("creation_time", "title")
        )

        task_counts = {
            status: sum(1 for task in tasks if task.status == status)
            for status, _ in Task.Status.choices
        }

        lines = [
            "=" * 65,
            f"PROJECT BOARD: {board.name}",
            "=" * 65,
            f"Team        : {board.team.name}",
            f"Description : {board.description}",
            f"Board ID    : {board.id}",
            f"Status      : {board.status}",
            f"Created     : {board.creation_time.isoformat()}",
            f"Ended       : {board.end_time.isoformat() if board.end_time else 'Not closed'}",
            "",
            "TASK SUMMARY",
            "-" * 65,
            f"Total tasks : {len(tasks)}",
            f"Open        : {task_counts[Task.Status.OPEN]}",
            f"In Progress : {task_counts[Task.Status.IN_PROGRESS]}",
            f"Complete    : {task_counts[Task.Status.COMPLETE]}",
        ]

        for status, label in Task.Status.choices:
            lines.extend([
                "",
                f"{label.upper()} TASKS",
                "-" * 65
            ])

            matching_tasks = [
                task for task in tasks if task.status == status
            ]

            if not matching_tasks:
                lines.append("No tasks.")
                continue

            for index, task in enumerate(matching_tasks, start=1):
                lines.extend([
                    f"{index}. {task.title}",
                    f"   Description : {task.description}",
                    f"   Assigned to : {task.user.display_name} ({task.user.name})",
                    f"   Created     : {task.creation_time.isoformat()}",
                    f"   Ended       : {task.end_time.isoformat() if task.end_time else 'N/A'}",
                ])

        lines.extend(["", "=" * 65])

        output_dir = Path(settings.BASE_DIR) / "out"
        output_dir.mkdir(parents=True, exist_ok=True)

        safe_name = re.sub(
            r"[^a-zA-Z0-9_-]+", "_", board.name
        ).strip("_")

        filename = f"{safe_name}_{str(board.id)[:8]}.txt"
        output_path = output_dir / filename

        output_path.write_text(
            "\n".join(lines),
            encoding="utf-8"
        )

        return json.dumps({"out_file": filename})
