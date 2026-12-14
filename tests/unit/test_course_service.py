import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.user import User
from app.models.course import Course
from app.core.security import hash_password
from app.services.course_service import (
    create_course,
    get_courses,
    get_course,
    update_course,
    delete_course
)


@pytest.fixture
def db():
    session = SessionLocal()
    user = User(
        full_name="Course Test User",
        email="course.test@example.com",
        password_hash=hash_password("TestPassword123!")
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    yield session, user.id

    session.query(Course).filter(
        Course.user_id == user.id
    ).delete()
    session.delete(user)
    session.commit()
    session.close()


def test_create_course(db):
    session, user_id = db
    course = create_course(
        session, user_id, "CSC301", "Database Systems", 3, "Semester 5"
    )
    assert course.course_code == "CSC301"


def test_get_courses(db):
    session, user_id = db
    create_course(session, user_id, "CSC302", "Operating Systems", 3, "Semester 5")
    assert len(get_courses(session, user_id)) == 1


def test_update_course(db):
    session, user_id = db
    course = create_course(
        session, user_id, "CSC303", "Software Engineering", 3, "Semester 5"
    )
    updated = update_course(
        session, user_id, course.id, course_name="Advanced Software Engineering"
    )
    assert updated.course_name == "Advanced Software Engineering"


def test_delete_course(db):
    session, user_id = db
    course = create_course(
        session, user_id, "CSC304", "Computer Networks", 3, "Semester 5"
    )
    assert delete_course(session, user_id, course.id)
    assert get_course(session, user_id, course.id) is None


def test_user_cannot_access_another_users_course(db):
    session, user_id = db
    course = create_course(
        session, user_id, "CSC305", "Compiler Construction", 3, "Semester 5"
    )
    assert get_course(session, user_id + 99999, course.id) is None


def test_duplicate_course_code(db):
    session, user_id = db
    create_course(session, user_id, "CSC306", "Artificial Intelligence", 3, "Semester 5")

    with pytest.raises(ValueError):
        create_course(session, user_id, "CSC306", "Machine Learning", 3, "Semester 5")


def test_invalid_credit_hours(db):
    session, user_id = db
    with pytest.raises(ValueError):
        create_course(session, user_id, "CSC307", "Networks", 10, "Semester 5")
