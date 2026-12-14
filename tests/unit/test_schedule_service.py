from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.services.schedule_service import generate_study_schedule


def make_task(task_id, title, days, hours, task_type="Assignment", status="Pending"):
    return SimpleNamespace(
        id=task_id,
        title=title,
        due_date=datetime.now(timezone.utc) + timedelta(days=days),
        estimated_hours=hours,
        task_type=task_type,
        priority="Medium",
        status=status
    )


def test_schedule_is_generated():
    tasks = [
        make_task(1, "Database Assignment", 2, 3),
        make_task(2, "Operating Systems Quiz", 3, 2)
    ]

    result = generate_study_schedule(
        tasks, daily_limit=6, start_date=date.today()
    )

    assert len(result["schedule"]) > 0
    assert result["total_hours"] == 5


def test_daily_limit_is_never_exceeded():
    tasks = [
        make_task(1, "Assignment One", 3, 5),
        make_task(2, "Assignment Two", 3, 5)
    ]

    result = generate_study_schedule(
        tasks, daily_limit=4, start_date=date.today()
    )

    daily_totals = {}

    for item in result["schedule"]:
        day = item["date"]
        daily_totals[day] = daily_totals.get(day, 0) + item["allocated_hours"]

    assert all(hours <= 4 for hours in daily_totals.values())


def test_completed_tasks_are_ignored():
    tasks = [
        make_task(1, "Completed Task", 2, 4, status="Completed")
    ]

    result = generate_study_schedule(
        tasks, start_date=date.today()
    )

    assert result["schedule"] == []
    assert result["total_hours"] == 0


def test_insufficient_time_is_reported():
    tasks = [
        make_task(1, "Large Project", 0, 20)
    ]

    result = generate_study_schedule(
        tasks, daily_limit=4, start_date=date.today()
    )

    assert result["total_hours"] == 4
    assert len(result["unscheduled"]) == 1
    assert result["unscheduled"][0]["remaining_hours"] == 16


def test_empty_task_list():
    result = generate_study_schedule([])

    assert result["schedule"] == []
    assert result["unscheduled"] == []


def test_invalid_daily_limit():
    with pytest.raises(ValueError):
        generate_study_schedule([], daily_limit=0)


def test_high_priority_task_is_scheduled_first():
    tasks = [
        make_task(1, "Other Task", 2, 2, "Other"),
        make_task(2, "Urgent Exam", 2, 2, "Exam")
    ]

    result = generate_study_schedule(
        tasks, daily_limit=2, start_date=date.today()
    )

    assert result["schedule"][0]["task_id"] == 2

def test_prerequisite_is_scheduled_before_dependent_task():
    prerequisite = make_task(10, "Research", 3, 2)
    dependent = make_task(11, "Final Report", 3, 2)

    dependency = SimpleNamespace(
        task_id=dependent.id,
        depends_on_task_id=prerequisite.id
    )

    result = generate_study_schedule(
        [prerequisite, dependent],
        daily_limit=4,
        start_date=date.today(),
        dependencies=[dependency]
    )

    scheduled_ids = [
        item["task_id"] for item in result["schedule"]
    ]

    assert scheduled_ids.index(10) < scheduled_ids.index(11)


def test_prerequisite_can_finish_before_dependent_same_day():
    prerequisite = make_task(20, "Research", 3, 2)
    dependent = make_task(21, "Report", 3, 2)

    dependency = SimpleNamespace(
        task_id=dependent.id,
        depends_on_task_id=prerequisite.id
    )

    result = generate_study_schedule(
        [prerequisite, dependent],
        daily_limit=4,
        start_date=date.today(),
        dependencies=[dependency]
    )

    assert len(result["schedule"]) == 2
    assert result["schedule"][0]["task_id"] == 20
    assert result["schedule"][1]["task_id"] == 21
    assert result["schedule"][0]["date"] == result["schedule"][1]["date"]


def test_incomplete_prerequisite_blocks_dependent_task():
    prerequisite = make_task(30, "Research", 0, 8)
    dependent = make_task(31, "Final Report", 3, 2)

    dependency = SimpleNamespace(
        task_id=dependent.id,
        depends_on_task_id=prerequisite.id
    )

    result = generate_study_schedule(
        [prerequisite, dependent],
        daily_limit=2,
        start_date=date.today(),
        dependencies=[dependency]
    )

    assert 31 not in [
        item["task_id"] for item in result["schedule"]
    ]

    assert 31 in [
        item["task_id"] for item in result["blocked_tasks"]
    ]


def test_completed_prerequisite_allows_dependent_task():
    prerequisite = make_task(
        40, "Completed Research", 3, 5, status="Completed"
    )
    dependent = make_task(41, "Final Report", 3, 2)

    dependency = SimpleNamespace(
        task_id=dependent.id,
        depends_on_task_id=prerequisite.id
    )

    result = generate_study_schedule(
        [prerequisite, dependent],
        daily_limit=4,
        start_date=date.today(),
        dependencies=[dependency]
    )

    assert 41 in [
        item["task_id"] for item in result["schedule"]
    ]
    assert result["blocked_tasks"] == []
