from datetime import datetime, timezone

TASK_IMPORTANCE = {
    "Exam": 10,
    "Project": 8,
    "Assignment": 7,
    "Quiz": 6,
    "Other": 5
}


def calculate_task_priority(task, current_time=None):
    if current_time is None:
        current_time = datetime.now(timezone.utc)

    if task.status == "Completed":
        return {
            "score": 0,
            "level": "Completed",
            "reason": "Task already completed."
        }

    due_date = task.due_date

    if due_date.tzinfo is None:
        due_date = due_date.replace(tzinfo=timezone.utc)

    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=timezone.utc)

    remaining_hours = (
        due_date - current_time
    ).total_seconds() / 3600

    if remaining_hours < 0:
        urgency_score = 50
        deadline_reason = "Deadline has passed."
    elif remaining_hours <= 24:
        urgency_score = 50
        deadline_reason = "Due within 24 hours."
    elif remaining_hours <= 72:
        urgency_score = 40
        deadline_reason = "Due within 3 days."
    elif remaining_hours <= 168:
        urgency_score = 30
        deadline_reason = "Due within 7 days."
    elif remaining_hours <= 336:
        urgency_score = 20
        deadline_reason = "Due within 14 days."
    else:
        urgency_score = 10
        deadline_reason = "More than 14 days remaining."

    importance_score = TASK_IMPORTANCE.get(
        task.task_type, 5
    ) * 3

    workload_score = min(
        task.estimated_hours * 2, 20
    )

    progress_score = 10 if task.status == "Pending" else 5

    total_score = (
        urgency_score
        + importance_score
        + workload_score
        + progress_score
    )

    if total_score >= 90:
        level = "Critical"
    elif total_score >= 70:
        level = "High"
    elif total_score >= 50:
        level = "Medium"
    else:
        level = "Low"

    return {
        "score": total_score,
        "level": level,
        "reason": deadline_reason
    }


def rank_tasks(tasks, current_time=None):
    active_tasks = [
        task for task in tasks
        if task.status != "Completed"
    ]

    return sorted(
        active_tasks,
        key=lambda task: (
            calculate_task_priority(
                task, current_time
            )["score"],
            task.due_date
        ),
        reverse=True
    )
