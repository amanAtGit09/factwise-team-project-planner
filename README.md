# Team Project Planner

A Django-based team project planner that provides JSON-based APIs for managing users, teams, project boards, and tasks. It uses Django ORM with SQLite for local persistence and generates text-based board exports.

## Features

- **User Management:** Create, list, describe, update users, and retrieve their associated teams.
- **Team Management:** Create, list, describe, and update teams; add or remove members; list team members.
- **Project Boards:** Create boards for teams, list open boards, and close boards when all tasks are complete.
- **Task Management:** Assign tasks to team members and update task statuses (`OPEN`, `IN_PROGRESS`, `COMPLETE`).
- **Board Export:** Generate a formatted `.txt` report containing board details and task information.

## Technology Stack

- Python
- Django
- SQLite
- Django ORM

## Database Schema

The application uses five models with UUID primary keys and relational constraints.

```mermaid
erDiagram
    USER ||--o{ TEAM : administers
    USER ||--o{ TEAM_MEMBERSHIP : joins
    TEAM ||--o{ TEAM_MEMBERSHIP : includes
    TEAM ||--o{ PROJECT_BOARD : owns
    PROJECT_BOARD ||--o{ TASK : contains
    USER ||--o{ TASK : assigned_to

    USER {
        UUID id PK
        VARCHAR name UK
        VARCHAR display_name
        VARCHAR description
        DATETIME creation_time
    }

    TEAM {
        UUID id PK
        VARCHAR name UK
        VARCHAR description
        UUID admin_id FK
        DATETIME creation_time
    }

    TEAM_MEMBERSHIP {
        UUID id PK
        UUID team_id FK
        UUID user_id FK
        DATETIME creation_time
    }

    PROJECT_BOARD {
        UUID id PK
        UUID team_id FK
        VARCHAR name
        VARCHAR description
        VARCHAR status
        DATETIME creation_time
        DATETIME end_time
    }

    TASK {
        UUID id PK
        UUID board_id FK
        UUID user_id FK
        VARCHAR title
        VARCHAR description
        VARCHAR status
        DATETIME creation_time
        DATETIME end_time
    }
```

## Project Structure

```text
.
├── config/                 # Django project configuration
├── planner/                # Main application
│   ├── models.py           # Database models
│   ├── user_service.py     # User APIs
│   ├── team_service.py     # Team APIs
│   ├── board_service.py    # Board and task APIs
│   ├── tests_user.py
│   ├── tests_team.py
│   ├── tests_board.py
│   └── migrations/
├── scripts/                # Utility scripts
├── db/                     # Local database storage
├── out/                    # Generated board reports
├── manage.py
├── requirements.txt
└── README.md
```
## Application Architecture

The application follows a layered architecture, separating service-level business logic from database operations and report generation.

```mermaid
flowchart TB
    A["Application Consumers<br/>Tests / Utility Scripts"]

    subgraph DJ["Django Application"]
        direction TB

        subgraph SL["Service Layer"]
            direction LR
            U["UserService"]
            T["TeamService"]
            B["BoardService"]
        end

        subgraph ML["Data Layer"]
            M["Django ORM"]
            MODELS["Models<br/>User · Team · TeamMembership<br/>ProjectBoard · Task"]
        end

        U <-->|"Read / Write"| M
        T <-->|"Read / Write"| M
        B <-->|"Read / Write"| M
        M --> MODELS
    end

    DB[("SQLite Database")]
    EXPORT["Board Export Generation"]
    FILE["out/<br/>Text Reports"]

    A --> U
    A --> T
    A --> B

    MODELS <-->|"Read / Write"| DB
    B --> EXPORT
    EXPORT --> FILE
```

- **Application Consumers:** Invoke service methods using JSON inputs.
- **Service Layer:** Handles user, team, membership, project board, and task operations.
- **Data Layer:** Uses Django ORM and application models to retrieve and persist data.
- **SQLite:** Provides local database persistence.
- **Board Export:** Generates formatted text reports and stores them in the `out/` directory.

## Design Decisions

1. **Django ORM and SQLite:** Django ORM provides structured data models, relationships, constraints, and transaction support. SQLite provides simple local persistence without requiring an external database server.

2. **Separate Membership Model:** Team membership is represented through a separate `TeamMembership` model. This allows users to belong to multiple teams while preventing duplicate memberships.

3. **Data Integrity:** UUIDs are used as primary keys. Database-level unique constraints prevent duplicate usernames, duplicate team names, duplicate board names within a team, duplicate task titles within a board, and duplicate team memberships.

4. **Team Administration:** A team's administrator is automatically added as a team member. When the administrator changes, the new administrator is also added to the membership list.

5. **Board and Task Lifecycle:** Boards can only be closed when all their tasks are complete. Closed boards cannot be modified by adding new tasks or updating task statuses.

6. **Modular Services:** User, team, and board operations are implemented in separate service classes extending the provided base interfaces. This keeps business logic separate from database models.

## Assumptions

- Multiple project boards can belong to the same team; board names must be unique within that team.
- The `add_task` interface in the provided base class does not include a `board_id`. The implementation accepts `board_id` to identify the board receiving the task.
- The `user_id` supplied when creating a task identifies the user assigned to that task. The assigned user must belong to the board's team.
- The team administrator must remain a team member. The administrator must be transferred before removing them from the team.
- Adding an existing team member does not create a duplicate membership.
- The membership creation timestamp is used as the timestamp when retrieving a user's teams.
- Board and task creation timestamps default to the current time when not supplied.
- Task completion records an end timestamp. Reopening a task clears that timestamp.
- The provided APIs do not include an acting-user or authentication parameter, so caller-based authorization is outside the scope of this implementation.

## Persistence and Export

Application data is stored locally in:

```text
db/factwise.sqlite3
```

Generated board reports are saved in the `out/` directory as text files.

The `out/` directory includes a sample board report for inspection, demonstrating tasks across the `OPEN`, `IN_PROGRESS`, and `COMPLETE` statuses.

The database files are not included in the final submission ZIP. They are generated locally when the application is initialized and migrations are applied.

## Future Enhancements

The following features are potential extensions and are not part of the current implementation:

- **Authentication and Authorization:** Introduce user authentication and role-based access control.
- **Admin-Level Controls:** Restrict team administration, membership changes, and board management operations to authorized team administrators.
- **Task-Level Permissions:** Define permissions for assigning tasks, updating task statuses, and managing project boards.
- **REST API Layer:** Expose the existing service functionality through HTTP endpoints.
- **Audit Logging:** Maintain a history of important actions, such as membership changes, task updates, and board closure.

## Setup and Execution

### 1. Clone the repository

```bash
git clone https://github.com/amanAtGit09/factwise-team-project-planner.git
cd factwise-team-project-planner
```

### 2. Create and activate a virtual environment

**Windows PowerShell:**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Apply database migrations

```bash
python manage.py migrate
```

### 5. Run tests

```bash
python manage.py test planner
```

The test suite covers user management, team management, project boards, task operations, and board export functionality.