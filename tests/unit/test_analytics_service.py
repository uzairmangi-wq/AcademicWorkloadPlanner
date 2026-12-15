from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import User, Course, Task
from app.services.analytics_service import get_progress_analytics


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine)
    Base.metadata.create_all(engine)
    session = TestingSession()
    yield session
    session.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def setup_data(db):
    user = User(
        full_name="Test User",
        email="analytics@example.com",
        password_hash="test_hash",
        is_active=True,
    )
    db.add(user)
    db.flush()

    course = Course(
        user_id=user.id,
        course_code="CSC101",
        course_name="Software Engineering",
        credit_hours=3,
        semester="5",
    )
    db.add(course)
    db.flush()

    now = datetime.now(timezone.utc)

    tasks = [
        Task(
            user_id=user.id,
            course_id=course.id,
            title="Completed Task",
            task_type="Assignment",
            priority="High",
            status="Completed",
            completed_at=now,
            due_date=now + timedelta(days=2),
            estimated_hours=2,
        ),
        Task(
            user_id=user.id,
            course_id=course.id,
            title="Pending Task",
            task_type="Quiz",
            priority="Medium",
            status="Pending",
            due_date=now + timedelta(days=3),
            estimated_hours=1,
        ),
        Task(
            user_id=user.id,
            course_id=course.id,
            title="In Progress Task",
            task_type="Project",
            priority="Low",
            status="In Progress",
            due_date=now + timedelta(days=5),
            estimated_hours=4,
        ),
    ]

    db.add_all(tasks)
    db.commit()

    return SimpleNamespace(user=user, course=course, tasks=tasks)


def test_total_courses_and_tasks(db, setup_data):
    result = get_progress_analytics(db, setup_data.user.id)
    assert result["total_courses"] == 1
    assert result["total_tasks"] == 3


def test_task_status_counts(db, setup_data):
    result = get_progress_analytics(db, setup_data.user.id)
    assert result["completed_tasks"] == 1
    assert result["pending_tasks"] == 1
    assert result["in_progress_tasks"] == 1


def test_completion_percentage(db, setup_data):
    result = get_progress_analytics(db, setup_data.user.id)
    assert result["completion_percentage"] == pytest.approx(33.33, abs=0.01)


def test_course_progress(db, setup_data):
    result = get_progress_analytics(db, setup_data.user.id)
    course = result["course_progress"][0]
    assert course["course_code"] == "CSC101"
    assert course["total_tasks"] == 3
    assert course["completed_tasks"] == 1


def test_priority_distribution(db, setup_data):
    result = get_progress_analytics(db, setup_data.user.id)
    assert result["priority_distribution"]["High"] == 0
    assert result["priority_distribution"]["Medium"] == 1
    assert result["priority_distribution"]["Low"] == 1


def test_upcoming_deadlines(db, setup_data):
    result = get_progress_analytics(db, setup_data.user.id)
    assert len(result["upcoming_deadlines"]) == 2


def test_user_data_is_isolated(db, setup_data):
    result = get_progress_analytics(db, 99999)
    assert result["total_courses"] == 0
    assert result["total_tasks"] == 0
    assert result["completion_percentage"] == 0


def test_empty_analytics(db):
    result = get_progress_analytics(db, 99999)
    assert result["total_courses"] == 0
    assert result["total_tasks"] == 0
    assert result["completed_tasks"] == 0
    assert result["course_progress"] == []


def test_weekly_completed_uses_completion_timestamp(db, setup_data):
    now = datetime.now(timezone.utc)
    result = get_progress_analytics(
        db,
        setup_data.user.id,
        current_time=now
    )
    assert result["weekly_completed_tasks"] == 1


def test_completed_task_without_timestamp_is_not_counted(db, setup_data):
    task = setup_data.tasks[0]
    task.completed_at = None
    db.commit()

    result = get_progress_analytics(
        db,
        setup_data.user.id,
        current_time=datetime.now(timezone.utc)
    )
    assert result["weekly_completed_tasks"] == 0
