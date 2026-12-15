from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.course import Course
from app.models.task import Task


def _as_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def get_progress_analytics(
    db: Session,
    user_id: int,
    current_time=None
):
    if current_time is None:
        current_time = datetime.now(timezone.utc)
    current_time = _as_utc(current_time)

    courses = db.scalars(
        select(Course)
        .where(Course.user_id == user_id)
        .order_by(Course.course_name)
    ).all()

    tasks = db.scalars(
        select(Task)
        .where(Task.user_id == user_id)
        .order_by(Task.due_date)
    ).all()

    total_courses = len(courses)
    total_tasks = len(tasks)

    completed = sum(task.status == "Completed" for task in tasks)
    pending = sum(task.status == "Pending" for task in tasks)
    in_progress = sum(task.status == "In Progress" for task in tasks)

    completion_percentage = (
        round((completed / total_tasks) * 100, 2)
        if total_tasks else 0
    )

    course_progress = []
    for course in courses:
        course_tasks = [
            task for task in tasks
            if task.course_id == course.id
        ]
        course_total = len(course_tasks)
        course_completed = sum(
            task.status == "Completed"
            for task in course_tasks
        )
        percentage = (
            round((course_completed / course_total) * 100, 2)
            if course_total else 0
        )
        course_progress.append({
            "course_id": course.id,
            "course_code": course.course_code,
            "course_name": course.course_name,
            "total_tasks": course_total,
            "completed_tasks": course_completed,
            "completion_percentage": percentage
        })

    priority_distribution = {
        priority: sum(
            task.priority == priority and task.status != "Completed"
            for task in tasks
        )
        for priority in ["Critical", "High", "Medium", "Low"]
    }

    upcoming_deadlines = []
    for task in tasks:
        due = _as_utc(task.due_date)
        if due >= current_time and task.status != "Completed":
            upcoming_deadlines.append({
                "task_id": task.id,
                "task_title": task.title,
                "course_id": task.course_id,
                "due_date": due.isoformat(),
                "priority": task.priority,
                "status": task.status
            })

    upcoming_deadlines.sort(key=lambda item: item["due_date"])

    week_start = current_time - timedelta(days=7)
    weekly_completed = sum(
        task.status == "Completed"
        and task.completed_at is not None
        and _as_utc(task.completed_at) >= week_start
        and _as_utc(task.completed_at) <= current_time
        for task in tasks
    )

    return {
        "total_courses": total_courses,
        "total_tasks": total_tasks,
        "completed_tasks": completed,
        "pending_tasks": pending,
        "in_progress_tasks": in_progress,
        "completion_percentage": completion_percentage,
        "course_progress": course_progress,
        "priority_distribution": priority_distribution,
        "upcoming_deadlines": upcoming_deadlines,
        "weekly_completed_tasks": weekly_completed
    }
