from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.services.conflict_service import (
    detect_deadline_conflicts,
    analyze_daily_workload,
    get_workload_conflicts
)


def make_task(title, due_date, hours, status="Pending"):
    return SimpleNamespace(
        title=title,
        due_date=due_date,
        estimated_hours=hours,
        status=status
    )


def test_multiple_deadlines_detected():
    deadline = datetime.now(timezone.utc) + timedelta(days=2)

    tasks = [
        make_task("Assignment", deadline, 2),
        make_task("Quiz", deadline, 1)
    ]

    conflicts = detect_deadline_conflicts(tasks)

    assert len(conflicts) == 1
    assert conflicts[0]["type"] == "Multiple Deadlines"
    assert conflicts[0]["task_count"] == 2


def test_separate_deadlines_have_no_conflict():
    tasks = [
        make_task(
            "Assignment",
            datetime.now(timezone.utc) + timedelta(days=2),
            2
        ),
        make_task(
            "Project",
            datetime.now(timezone.utc) + timedelta(days=5),
            3
        )
    ]

    assert detect_deadline_conflicts(tasks) == []


def test_completed_tasks_are_ignored():
    deadline = datetime.now(timezone.utc) + timedelta(days=2)

    tasks = [
        make_task("Assignment", deadline, 2),
        make_task("Completed Quiz", deadline, 1, "Completed")
    ]

    assert detect_deadline_conflicts(tasks) == []


def test_daily_workload_analysis():
    deadline = datetime.now(timezone.utc) + timedelta(days=3)

    tasks = [
        make_task("Assignment", deadline, 4),
        make_task("Project", deadline, 5)
    ]

    result = analyze_daily_workload(tasks)

    assert result[0]["total_hours"] == 9
    assert result[0]["overloaded"] is True


def test_workload_conflict_detected():
    deadline = datetime.now(timezone.utc) + timedelta(days=4)

    tasks = [
        make_task("Assignment", deadline, 8)
    ]

    conflicts = get_workload_conflicts(tasks)

    assert len(conflicts) == 1
    assert conflicts[0]["type"] == "Daily Workload Overload"


def test_invalid_daily_limit():
    with pytest.raises(ValueError):
        analyze_daily_workload([], daily_limit=0)
