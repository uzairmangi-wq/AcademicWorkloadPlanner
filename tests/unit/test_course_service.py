import uuid
from datetime import datetime, timedelta, timezone
import pytest

from app.models.user import User
from app.services.course_service import (
    create_course,
    get_courses,
    get_course,
    update_course,
    delete_course
)

from app.services.task_service import create_task
from app.core.security import hash_password


@pytest.fixture
def course_context(db):
    session = db

    user = User(
        full_name="Course Test User",
        email=f"course-{uuid.uuid4().hex}@example.com",
        password_hash=hash_password("TestPassword123!")
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    yield session, user.id


def test_create_course(course_context):
    session, user_id = course_context
    course = create_course(
        session, user_id, "CSC301", "Database Systems", 3, "Semester 5"
    )
    assert course.course_code == "CSC301"


def test_get_courses(course_context):
    session, user_id = course_context
    create_course(
        session, user_id, "CSC302", "Operating Systems", 3, "Semester 5"
    )
    assert len(get_courses(session, user_id)) == 1


def test_update_course(course_context):
    session, user_id = course_context
    course = create_course(
        session, user_id, "CSC303", "Software Engineering", 3, "Semester 5"
    )
    updated = update_course(
        session, user_id, course.id,
        course_name="Advanced Software Engineering"
    )
    assert updated.course_name == "Advanced Software Engineering"


def test_delete_course(course_context):
    session, user_id = course_context
    course = create_course(
        session, user_id, "CSC304", "Computer Networks", 3, "Semester 5"
    )
    assert delete_course(session, user_id, course.id)
    assert get_course(session, user_id, course.id) is None


def test_user_cannot_access_another_users_course(course_context):
    session, user_id = course_context
    course = create_course(
        session, user_id, "CSC305", "Compiler Construction", 3, "Semester 5"
    )
    assert get_course(session, user_id + 99999, course.id) is None


def test_duplicate_course_code(course_context):
    session, user_id = course_context
    create_course(
        session, user_id, "CSC306",
        "Artificial Intelligence", 3, "Semester 5"
    )

    with pytest.raises(ValueError):
        create_course(
            session, user_id, "CSC306",
            "Machine Learning", 3, "Semester 5"
        )


def test_invalid_credit_hours(course_context):
    session, user_id = course_context

    with pytest.raises(ValueError):
        create_course(
            session, user_id, "CSC307",
            "Networks", 10, "Semester 5"
        )


def test_delete_course_with_tasks_is_blocked(course_context):
    session, user_id = course_context

    course = create_course(
        session, user_id, "CSC308",
        "Data Structures", 3, "Semester 5"
    )

    task = create_task(
        session,
        user_id,
        course.id,
        "Data Structures Assignment",
        "Assignment",
        datetime.now(timezone.utc) + timedelta(days=3),
        2
    )

    with pytest.raises(ValueError, match="1 associated task"):
        delete_course(session, user_id, course.id)

    # Course and task must both remain in the database.
    assert get_course(session, user_id, course.id) is not None

    from app.services.task_service import get_task
    assert get_task(session, user_id, task.id) is not None
