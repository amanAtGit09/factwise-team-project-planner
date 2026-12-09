
import json
from pathlib import Path

from django.conf import settings
from django.test import TestCase

from planner.board_service import BoardService
from planner.models import ProjectBoard, Task
from planner.team_service import TeamService
from planner.user_service import UserService


class BoardServiceTests(TestCase):

    def setUp(self):
        self.board_service = BoardService()
        self.user_service = UserService()
        self.team_service = TeamService()

        user_response = self.user_service.create_user(json.dumps({
            "name": "aman",
            "display_name": "Aman Singh"
        }))
        self.user_id = json.loads(user_response)["id"]

        team_response = self.team_service.create_team(json.dumps({
            "name": "Development",
            "description": "Development team",
            "admin": self.user_id
        }))
        self.team_id = json.loads(team_response)["id"]

    def create_board(self):
        response = self.board_service.create_board(json.dumps({
            "name": "Backend",
            "description": "Backend development",
            "team_id": self.team_id
        }))
        return json.loads(response)["id"]

    def add_task(self, board_id, title="Implement API"):
        response = self.board_service.add_task(json.dumps({
            "board_id": board_id,
            "title": title,
            "description": "Implement the required API",
            "user_id": self.user_id
        }))
        return json.loads(response)["id"]

    def test_create_board(self):
        board_id = self.create_board()

        board = ProjectBoard.objects.get(id=board_id)

        self.assertEqual(board.name, "Backend")
        self.assertEqual(board.status, ProjectBoard.Status.OPEN)
        self.assertIsNotNone(board.creation_time)

    def test_duplicate_board_name(self):
        self.create_board()

        with self.assertRaises(ValueError):
            self.create_board()

    def test_add_task(self):
        board_id = self.create_board()
        task_id = self.add_task(board_id)

        task = Task.objects.get(id=task_id)

        self.assertEqual(task.title, "Implement API")
        self.assertEqual(str(task.user_id), self.user_id)
        self.assertEqual(task.status, Task.Status.OPEN)

    def test_list_open_boards(self):
        self.create_board()

        boards = json.loads(
            self.board_service.list_boards(
                json.dumps({"id": self.team_id})
            )
        )

        self.assertEqual(len(boards), 1)
        self.assertEqual(boards[0]["name"], "Backend")

    def test_cannot_close_board_with_incomplete_tasks(self):
        board_id = self.create_board()
        self.add_task(board_id)

        with self.assertRaises(ValueError):
            self.board_service.close_board(
                json.dumps({"id": board_id})
            )

    def test_close_board_after_completing_tasks(self):
        board_id = self.create_board()
        task_id = self.add_task(board_id)

        self.board_service.update_task_status(json.dumps({
            "id": task_id,
            "status": "COMPLETE"
        }))

        self.board_service.close_board(json.dumps({
            "id": board_id
        }))

        board = ProjectBoard.objects.get(id=board_id)

        self.assertEqual(board.status, ProjectBoard.Status.CLOSED)
        self.assertIsNotNone(board.end_time)

    def test_cannot_add_task_to_closed_board(self):
        board_id = self.create_board()

        self.board_service.close_board(json.dumps({
            "id": board_id
        }))

        with self.assertRaises(ValueError):
            self.add_task(board_id)

    def test_export_board(self):
        board_id = self.create_board()
        self.add_task(board_id)

        response = self.board_service.export_board(json.dumps({
            "id": board_id
        }))

        filename = json.loads(response)["out_file"]
        output_path = Path(settings.BASE_DIR) / "out" / filename

        self.assertTrue(output_path.exists())

        content = output_path.read_text(encoding="utf-8")
        self.assertIn("PROJECT BOARD: Backend", content)
        self.assertIn("Implement API", content)

        output_path.unlink()
