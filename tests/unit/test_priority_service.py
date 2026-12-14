from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.services.priority_service import (
    calculate_task_priority,
    rank_tasks
)


def make_task(task_type, days, hours, status="Pending"):
    return SimpleNamespace(
        task_type=task_type,
        due_date=datetime.now(timezone.utc) + timedelta(days=days),
        estimated_hours=hours,
        status=status
    )


def test_exam_gets_higher_priority_than_other():
    exam = make_task("Exam", 5, 3)
    other = make_task("Other", 5, 3)

    assert (
        calculate_task_priority(exam)["score"]
        >
        calculate_task_priority(other)["score"]
    )


def test_urgent_task_gets_higher_priority():
    urgent = make_task("Assignment", 1, 3)
    later = make_task("Assignment", 20, 3)

    assert (
        calculate_task_priority(urgent)["score"]
        >
        calculate_task_priority(later)["score"]
    )


def test_completed_task_has_zero_score():
    task = make_task("Exam", 1, 5, "Completed")

    result = calculate_task_priority(task)

    assert result["score"] == 0
    assert result["level"] == "Completed"


def test_high_workload_increases_priority():
    small = make_task("Project", 5, 2)
    large = make_task("Project", 5, 8)

    assert (
        calculate_task_priority(large)["score"]
        >
        calculate_task_priority(small)["score"]
    )


def test_overdue_task_is_urgent():
    overdue = make_task("Assignment", -2, 3)

    result = calculate_task_priority(overdue)

    assert result["score"] > 0
    assert result["level"] in {"Critical", "High", "Medium", "Low"}


def test_rank_tasks_excludes_completed():
    tasks = [
        make_task("Exam", 2, 4),
        make_task("Assignment", 5, 2),
        make_task("Project", 3, 5, "Completed")
    ]

    ranked = rank_tasks(tasks)

    assert len(ranked) == 2
    assert all(task.status != "Completed" for task in ranked)
