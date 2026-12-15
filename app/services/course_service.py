from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.course import Course
from app.models.task import Task


def create_course(
    db: Session,
    user_id: int,
    course_code: str,
    course_name: str,
    credit_hours: int,
    semester: str,
    instructor: str | None = None
) -> Course:

    course_code = course_code.strip().upper()
    course_name = course_name.strip()
    semester = semester.strip()
    instructor = instructor.strip() if instructor else None

    if not course_code or not course_name or not semester:
        raise ValueError("Course code, name and semester are required.")

    if len(course_code) > 30 or len(course_name) > 150:
        raise ValueError("Course information exceeds allowed length.")

    if len(semester) > 30:
        raise ValueError("Semester name is too long.")

    if instructor and len(instructor) > 100:
        raise ValueError("Instructor name is too long.")

    if not isinstance(credit_hours, int) or isinstance(credit_hours, bool):
        raise ValueError("Credit hours must be a whole number.")

    if not 1 <= credit_hours <= 6:
        raise ValueError("Credit hours must be between 1 and 6.")

    existing = db.scalar(
        select(Course).where(
            Course.user_id == user_id,
            Course.course_code == course_code
        )
    )

    if existing:
        raise ValueError("This course code already exists.")

    course = Course(
        user_id=user_id,
        course_code=course_code,
        course_name=course_name,
        credit_hours=credit_hours,
        semester=semester,
        instructor=instructor
    )

    db.add(course)
    db.commit()
    db.refresh(course)

    return course


def get_courses(db: Session, user_id: int) -> list[Course]:
    statement = (
        select(Course)
        .where(Course.user_id == user_id)
        .order_by(Course.course_name)
    )
    return list(db.scalars(statement).all())


def get_course(
    db: Session,
    user_id: int,
    course_id: int
) -> Course | None:

    return db.scalar(
        select(Course).where(
            Course.id == course_id,
            Course.user_id == user_id
        )
    )


def update_course(
    db: Session,
    user_id: int,
    course_id: int,
    **updates
) -> Course:

    course = get_course(db, user_id, course_id)

    if not course:
        raise ValueError("Course not found.")

    allowed_fields = {
        "course_code",
        "course_name",
        "credit_hours",
        "semester",
        "instructor"
    }

    if not updates or not set(updates).issubset(allowed_fields):
        raise ValueError("Invalid course update fields.")

    if "course_code" in updates:
        updates["course_code"] = updates["course_code"].strip().upper()
        if not updates["course_code"] or len(updates["course_code"]) > 30:
            raise ValueError("Invalid course code.")

    if "course_name" in updates:
        updates["course_name"] = updates["course_name"].strip()
        if not updates["course_name"] or len(updates["course_name"]) > 150:
            raise ValueError("Invalid course name.")

    if "semester" in updates:
        updates["semester"] = updates["semester"].strip()
        if not updates["semester"] or len(updates["semester"]) > 30:
            raise ValueError("Invalid semester.")

    if "instructor" in updates:
        value = updates["instructor"]
        if value is not None:
            value = value.strip()
            if not value or len(value) > 100:
                raise ValueError("Invalid instructor name.")
        updates["instructor"] = value

    if "credit_hours" in updates:
        value = updates["credit_hours"]
        if (
            not isinstance(value, int)
            or isinstance(value, bool)
            or not 1 <= value <= 6
        ):
            raise ValueError("Credit hours must be between 1 and 6.")

    if "course_code" in updates:
        duplicate = db.scalar(
            select(Course).where(
                Course.user_id == user_id,
                Course.course_code == updates["course_code"],
                Course.id != course_id
            )
        )
        if duplicate:
            raise ValueError("This course code already exists.")

    for field, value in updates.items():
        setattr(course, field, value)

    db.commit()
    db.refresh(course)

    return course


def delete_course(
    db: Session,
    user_id: int,
    course_id: int
) -> bool:

    course = get_course(db, user_id, course_id)

    if not course:
        return False

    task_count = db.scalar(
        select(func.count())
        .select_from(Task)
        .where(Task.course_id == course_id)
    ) or 0

    if task_count:
        raise ValueError(
            f"Cannot delete this course because it has {task_count} "
            "associated task(s). Remove or reassign those tasks first."
        )

    db.delete(course)
    db.commit()

    return True
