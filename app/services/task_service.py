from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.task import Task
from app.models.course import Course


TASK_TYPES = {"Assignment", "Quiz", "Exam", "Project", "Other"}
PRIORITIES = {"Low", "Medium", "High"}
STATUSES = {"Pending", "In Progress", "Completed"}


def validate_task_data(
    title,
    task_type,
    priority,
    status,
    due_date,
    estimated_hours
):
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Task title is required.")

    if len(title.strip()) > 150:
        raise ValueError("Task title is too long.")

    if task_type not in TASK_TYPES:
        raise ValueError("Invalid task type.")

    if priority not in PRIORITIES:
        raise ValueError("Invalid priority.")

    if status not in STATUSES:
        raise ValueError("Invalid task status.")

    if not isinstance(due_date, datetime):
        raise ValueError("Due date must be a datetime value.")

    if (
        not isinstance(estimated_hours, int)
        or isinstance(estimated_hours, bool)
        or not 1 <= estimated_hours <= 500
    ):
        raise ValueError("Estimated hours must be between 1 and 500.")


def create_task(
    db: Session,
    user_id: int,
    course_id: int,
    title: str,
    task_type: str,
    due_date: datetime,
    estimated_hours: int,
    description: str | None = None,
    priority: str = "Medium",
    status: str = "Pending"
) -> Task:

    validate_task_data(
        title, task_type, priority, status,
        due_date, estimated_hours
    )

    course = db.scalar(
        select(Course).where(
            Course.id == course_id,
            Course.user_id == user_id
        )
    )

    if not course:
        raise ValueError("Course not found for this user.")

    if description is not None and not isinstance(description, str):
        raise ValueError("Description must be text.")

    task = Task(
        user_id=user_id,
        course_id=course_id,
        title=title.strip(),
        description=description,
        task_type=task_type,
        priority=priority,
        status=status,
        due_date=due_date,
        estimated_hours=estimated_hours
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    return task


def get_tasks(db: Session, user_id: int) -> list[Task]:
    statement = (
        select(Task)
        .where(Task.user_id == user_id)
        .order_by(Task.due_date)
    )
    return list(db.scalars(statement).all())


def get_task(
    db: Session,
    user_id: int,
    task_id: int
) -> Task | None:

    return db.scalar(
        select(Task).where(
            Task.id == task_id,
            Task.user_id == user_id
        )
    )


def update_task(
    db: Session,
    user_id: int,
    task_id: int,
    **updates
) -> Task:

    task = get_task(db, user_id, task_id)

    if not task:
        raise ValueError("Task not found.")

    allowed_fields = {
        "course_id",
        "title",
        "description",
        "task_type",
        "priority",
        "status",
        "due_date",
        "estimated_hours"
    }

    if not updates or not set(updates).issubset(allowed_fields):
        raise ValueError("Invalid task update fields.")

    if "course_id" in updates:
        course = db.scalar(
            select(Course).where(
                Course.id == updates["course_id"],
                Course.user_id == user_id
            )
        )
        if not course:
            raise ValueError("Course not found for this user.")

    values = {
        "title": updates.get("title", task.title),
        "task_type": updates.get("task_type", task.task_type),
        "priority": updates.get("priority", task.priority),
        "status": updates.get("status", task.status),
        "due_date": updates.get("due_date", task.due_date),
        "estimated_hours": updates.get(
            "estimated_hours", task.estimated_hours
        )
    }

    validate_task_data(**values)

    if "description" in updates:
        description = updates["description"]
        if description is not None and not isinstance(description, str):
            raise ValueError("Description must be text.")

    for field, value in updates.items():
        setattr(task, field, value)

    db.commit()
    db.refresh(task)

    return task


def delete_task(
    db: Session,
    user_id: int,
    task_id: int
) -> bool:

    task = get_task(db, user_id, task_id)

    if not task:
        return False

    db.delete(task)
    db.commit()

    return True
