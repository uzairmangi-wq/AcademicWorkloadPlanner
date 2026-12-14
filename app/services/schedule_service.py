from datetime import datetime, timedelta, timezone

from app.services.priority_service import calculate_task_priority


def generate_study_schedule(
    tasks,
    daily_limit=6,
    start_date=None,
    dependencies=None
):
    if (
        not isinstance(daily_limit, int)
        or isinstance(daily_limit, bool)
        or daily_limit <= 0
    ):
        raise ValueError("Daily study limit must be a positive whole number.")

    if start_date is None:
        start_date = datetime.now(timezone.utc).date()

    all_tasks = list(tasks)

    if not all_tasks:
        return {
            "schedule": [],
            "unscheduled": [],
            "blocked_tasks": [],
            "total_hours": 0,
            "daily_limit": daily_limit
        }

    def get_due_date(task):
        due = task.due_date
        if due.tzinfo is None:
            due = due.replace(tzinfo=timezone.utc)
        return due.date()

    active_tasks = [
        task for task in all_tasks
        if task.status != "Completed"
    ]

    if not active_tasks:
        return {
            "schedule": [],
            "unscheduled": [],
            "blocked_tasks": [],
            "total_hours": 0,
            "daily_limit": daily_limit
        }

    task_lookup = {task.id: task for task in all_tasks}

    remaining = {
        task.id: task.estimated_hours
        for task in active_tasks
    }

    completed_ids = {
        task.id for task in all_tasks
        if task.status == "Completed"
    }

    prerequisites = {}

    for dependency in dependencies or []:
        prerequisites.setdefault(
            dependency.task_id, []
        ).append(dependency.depends_on_task_id)

    latest_due_date = max(
        get_due_date(task) for task in active_tasks
    )

    if (latest_due_date - start_date).days > 365:
        raise ValueError("Schedule horizon cannot exceed 365 days.")

    schedule = []
    current_day = start_date

    while current_day <= latest_due_date:
        available_hours = daily_limit

        # Recheck eligibility after every allocation.
        # This allows a dependent task to be scheduled
        # after its prerequisite has been fully allocated.
        while available_hours > 0:
            candidates = []

            for task in active_tasks:
                if remaining[task.id] <= 0:
                    continue

                required = prerequisites.get(task.id, [])

                ready = all(
                    prerequisite_id in completed_ids
                    or (
                        prerequisite_id in remaining
                        and remaining[prerequisite_id] == 0
                    )
                    for prerequisite_id in required
                )

                deadline_allows_scheduling = (
                    get_due_date(task) >= current_day
                    or current_day == start_date
                )

                if ready and deadline_allows_scheduling:
                    candidates.append(task)

            if not candidates:
                break

            candidates.sort(
                key=lambda task: (
                    -calculate_task_priority(task)["score"],
                    get_due_date(task)
                )
            )

            task = candidates[0]

            allocated = min(
                remaining[task.id],
                available_hours
            )

            schedule.append({
                "date": current_day.isoformat(),
                "task_id": task.id,
                "task_title": task.title,
                "allocated_hours": allocated,
                "priority": calculate_task_priority(task)["level"],
                "deadline": get_due_date(task).isoformat(),
                "overdue": get_due_date(task) < current_day
            })

            remaining[task.id] -= allocated
            available_hours -= allocated

        current_day += timedelta(days=1)

    unscheduled = []
    blocked_tasks = []

    for task_id, hours in remaining.items():
        if hours <= 0:
            continue

        task = task_lookup[task_id]
        required = prerequisites.get(task_id, [])

        unmet = [
            prerequisite_id
            for prerequisite_id in required
            if prerequisite_id not in completed_ids
            and (
                prerequisite_id not in remaining
                or remaining[prerequisite_id] > 0
            )
        ]

        if unmet:
            reason = "Blocked by incomplete or unscheduled prerequisite."
            blocked_tasks.append({
                "task_id": task.id,
                "task_title": task.title,
                "blocked_by": unmet
            })
        else:
            reason = "Insufficient available study hours before deadline."

        unscheduled.append({
            "task_id": task.id,
            "task_title": task.title,
            "remaining_hours": hours,
            "deadline": get_due_date(task).isoformat(),
            "reason": reason
        })

    return {
        "schedule": schedule,
        "unscheduled": unscheduled,
        "blocked_tasks": blocked_tasks,
        "total_hours": sum(
            item["allocated_hours"] for item in schedule
        ),
        "daily_limit": daily_limit
    }

