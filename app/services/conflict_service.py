from collections import defaultdict
from datetime import datetime, timedelta, timezone


def normalize_datetime(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def detect_deadline_conflicts(tasks):
    conflicts = []

    active_tasks = [
        task for task in tasks
        if task.status != "Completed"
    ]

    daily_groups = defaultdict(list)

    for task in active_tasks:
        due_date = normalize_datetime(task.due_date)

        daily_groups[due_date.date()].append(task)

    for deadline, grouped_tasks in daily_groups.items():
        if len(grouped_tasks) > 1:
            conflicts.append({
                "type": "Multiple Deadlines",
                "date": deadline.isoformat(),
                "task_count": len(grouped_tasks),
                "tasks": [task.title for task in grouped_tasks],
                "message": (
                    f"{len(grouped_tasks)} tasks share a deadline "
                    f"on {deadline}."
                )
            })

    return conflicts


def analyze_daily_workload(tasks, daily_limit=6):
    if daily_limit <= 0:
        raise ValueError("Daily workload limit must be positive.")

    daily_workload = defaultdict(int)

    for task in tasks:
        if task.status == "Completed":
            continue

        due_date = normalize_datetime(task.due_date)

        daily_workload[due_date.date()] += task.estimated_hours

    results = []

    for day, hours in sorted(daily_workload.items()):
        results.append({
            "date": day.isoformat(),
            "total_hours": hours,
            "daily_limit": daily_limit,
            "overloaded": hours > daily_limit,
            "remaining_hours": max(0, daily_limit - hours)
        })

    return results


def get_workload_conflicts(tasks, daily_limit=6):
    conflicts = []

    for day in analyze_daily_workload(tasks, daily_limit):
        if day["overloaded"]:
            conflicts.append({
                "type": "Daily Workload Overload",
                "date": day["date"],
                "total_hours": day["total_hours"],
                "daily_limit": day["daily_limit"],
                "message": (
                    f"Workload is {day['total_hours']} hours, "
                    f"exceeding the {day['daily_limit']}-hour daily limit."
                )
            })

    return conflicts
