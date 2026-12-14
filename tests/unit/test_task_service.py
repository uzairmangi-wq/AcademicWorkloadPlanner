import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.models.user import User
from app.models.course import Course
from app.models.task import Task
from app.core.security import hash_password

from app.services.task_service import (
    create_task,
    get_tasks,
    get_task,
    update_task,
    delete_task
)


@pytest.fixture
def task_context(db):
    session = db

    user = User(
        full_name="Task Test User",
        email=f"task-{uuid.uuid4().hex}@example.com",
        password_hash=hash_password("TestPassword123!")
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    course = Course(
        user_id=user.id,
        course_code="TEST101",
        course_name="Test Course",
        credit_hours=3,
        semester="Semester 5"
    )

    session.add(course)
    session.commit()
    session.refresh(course)

    yield session, user.id, course.id


def test_create_task(task_context):
    session, user_id, course_id = task_context

    task = create_task(
        session, user_id, course_id,
        "Database Assignment", "Assignment",
        datetime.now(timezone.utc) + timedelta(days=3),
        4
    )

    assert task.title == "Database Assignment"
    assert task.status == "Pending"


def test_get_tasks(task_context):
    session, user_id, course_id = task_context

    create_task(
        session, user_id, course_id,
        "Operating Systems Quiz", "Quiz",
        datetime.now(timezone.utc) + timedelta(days=2),
        2
    )

    assert len(get_tasks(session, user_id)) == 1


def test_update_task(task_context):
    session, user_id, course_id = task_context

    task = create_task(
        session, user_id, course_id,
        "Compiler Assignment", "Assignment",
        datetime.now(timezone.utc) + timedelta(days=4),
        3
    )

    updated = update_task(
        session, user_id, task.id,
        status="In Progress",
        priority="High"
    )

    assert updated.status == "In Progress"
    assert updated.priority == "High"


def test_delete_task(task_context):
    session, user_id, course_id = task_context

    task = create_task(
        session, user_id, course_id,
        "Networks Project", "Project",
        datetime.now(timezone.utc) + timedelta(days=5),
        5
    )

    assert delete_task(session, user_id, task.id)
    assert get_task(session, user_id, task.id) is None


def test_user_cannot_access_another_users_task(task_context):
    session, user_id, course_id = task_context

    task = create_task(
        session, user_id, course_id,
        "Security Assignment", "Assignment",
        datetime.now(timezone.utc) + timedelta(days=2),
        2
    )

    assert get_task(session, user_id + 99999, task.id) is None


def test_user_cannot_use_another_users_course(task_context):
    session, user_id, course_id = task_context

    with pytest.raises(ValueError):
        create_task(
            session, user_id + 99999, course_id,
            "Unauthorized Task", "Assignment",
            datetime.now(timezone.utc) + timedelta(days=2),
            2
        )


def test_invalid_estimated_hours(task_context):
    session, user_id, course_id = task_context

    with pytest.raises(ValueError):
        create_task(
            session, user_id, course_id,
            "Invalid Task", "Assignment",
            datetime.now(timezone.utc) + timedelta(days=2),
            0
        )
