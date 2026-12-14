import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User
from app.models.course import Course
from app.models.task import Task
from app.models.task_dependency import TaskDependency
from app.services.task_service import create_task, update_task
from app.services.dependency_service import (
    add_dependency,
    get_dependencies,
    remove_dependency,
    get_blocked_tasks,
)


@pytest.fixture
def db():
    session = SessionLocal()

    suffix = uuid.uuid4().hex
    user = User(
        full_name="Dependency Test User",
        email=f"dependency_{suffix}@example.com",
        password_hash=hash_password("TestPassword123!")
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    course = Course(
        user_id=user.id,
        course_code=f"DEP{suffix[:6]}",
        course_name="Dependency Testing",
        credit_hours=3,
        semester="Semester 5"
    )
    session.add(course)
    session.commit()
    session.refresh(course)

    yield session, user.id, course.id

    task_ids = session.scalars(
        select(Task.id).where(Task.user_id == user.id)
    ).all()

    if task_ids:
        session.query(TaskDependency).filter(
            (TaskDependency.task_id.in_(task_ids)) |
            (TaskDependency.depends_on_task_id.in_(task_ids))
        ).delete(synchronize_session=False)

        session.query(Task).filter(
            Task.id.in_(task_ids)
        ).delete(synchronize_session=False)

    session.query(Course).filter(
        Course.user_id == user.id
    ).delete(synchronize_session=False)

    session.delete(user)
    session.commit()
    session.close()


def make_task(session, user_id, course_id, title):
    return create_task(
        session,
        user_id,
        course_id,
        title,
        "Assignment",
        datetime.now(timezone.utc) + timedelta(days=7),
        3
    )


def test_add_and_get_dependency(db):
    session, user_id, course_id = db
    task = make_task(session, user_id, course_id, "Main Task")
    prerequisite = make_task(session, user_id, course_id, "Prerequisite")

    dependency = add_dependency(
        session, user_id, task.id, prerequisite.id
    )

    assert dependency.task_id == task.id
    assert dependency.depends_on_task_id == prerequisite.id

    dependencies = get_dependencies(session, user_id, task.id)
    assert len(dependencies) == 1
    assert dependencies[0].id == prerequisite.id


def test_duplicate_dependency_rejected(db):
    session, user_id, course_id = db
    task = make_task(session, user_id, course_id, "Main Task")
    prerequisite = make_task(session, user_id, course_id, "Prerequisite")

    add_dependency(session, user_id, task.id, prerequisite.id)

    with pytest.raises(ValueError):
        add_dependency(session, user_id, task.id, prerequisite.id)


def test_self_dependency_rejected(db):
    session, user_id, course_id = db
    task = make_task(session, user_id, course_id, "Same Task")

    with pytest.raises(ValueError):
        add_dependency(session, user_id, task.id, task.id)


def test_circular_dependency_rejected(db):
    session, user_id, course_id = db
    task_a = make_task(session, user_id, course_id, "Task A")
    task_b = make_task(session, user_id, course_id, "Task B")
    task_c = make_task(session, user_id, course_id, "Task C")

    add_dependency(session, user_id, task_a.id, task_b.id)
    add_dependency(session, user_id, task_b.id, task_c.id)

    with pytest.raises(ValueError):
        add_dependency(session, user_id, task_c.id, task_a.id)


def test_cross_user_dependency_rejected(db):
    session, user_id, course_id = db
    task = make_task(session, user_id, course_id, "User One Task")

    suffix = uuid.uuid4().hex
    other_user = User(
        full_name="Other User",
        email=f"other_{suffix}@example.com",
        password_hash=hash_password("TestPassword123!")
    )
    session.add(other_user)
    session.commit()
    session.refresh(other_user)

    other_course = Course(
        user_id=other_user.id,
        course_code=f"OTH{suffix[:6]}",
        course_name="Other Course",
        credit_hours=3,
        semester="Semester 5"
    )
    session.add(other_course)
    session.commit()
    session.refresh(other_course)

    other_task = make_task(
        session, other_user.id, other_course.id, "Other User Task"
    )

    with pytest.raises(ValueError):
        add_dependency(session, user_id, task.id, other_task.id)

    session.query(TaskDependency).filter(
        (TaskDependency.task_id == other_task.id) |
        (TaskDependency.depends_on_task_id == other_task.id)
    ).delete(synchronize_session=False)
    session.delete(other_task)
    session.delete(other_course)
    session.delete(other_user)
    session.commit()


def test_blocked_task_until_prerequisite_completed(db):
    session, user_id, course_id = db
    task = make_task(session, user_id, course_id, "Final Assignment")
    prerequisite = make_task(session, user_id, course_id, "Research")

    add_dependency(session, user_id, task.id, prerequisite.id)

    blocked = get_blocked_tasks(session, user_id)
    assert task.id in [item.id for item in blocked]

    update_task(
        session, user_id, prerequisite.id, status="Completed"
    )

    blocked = get_blocked_tasks(session, user_id)
    assert task.id not in [item.id for item in blocked]


def test_remove_dependency(db):
    session, user_id, course_id = db
    task = make_task(session, user_id, course_id, "Main Task")
    prerequisite = make_task(session, user_id, course_id, "Prerequisite")

    add_dependency(session, user_id, task.id, prerequisite.id)

    assert remove_dependency(
        session, user_id, task.id, prerequisite.id
    ) is True

    assert remove_dependency(
        session, user_id, task.id, prerequisite.id
    ) is False

    assert get_dependencies(session, user_id, task.id) == []


def test_nonexistent_task_rejected(db):
    session, user_id, course_id = db

    with pytest.raises(ValueError):
        add_dependency(session, user_id, 999999, 999998)


def test_get_dependencies_rejects_another_users_task(db):
    session, user_id, course_id = db

    with pytest.raises(ValueError):
        get_dependencies(session, user_id + 99999, 999999)
