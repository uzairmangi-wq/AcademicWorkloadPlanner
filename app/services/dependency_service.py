from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.task import Task
from app.models.task_dependency import TaskDependency


def get_dependencies(
    db: Session,
    user_id: int,
    task_id: int
) -> list[Task]:

    task = db.scalar(
        select(Task).where(
            Task.id == task_id,
            Task.user_id == user_id
        )
    )

    if not task:
        raise ValueError("Task not found.")

    statement = (
        select(Task)
        .join(
            TaskDependency,
            Task.id == TaskDependency.depends_on_task_id
        )
        .where(
            TaskDependency.task_id == task_id,
            Task.user_id == user_id
        )
    )

    return list(db.scalars(statement).all())


def add_dependency(
    db: Session,
    user_id: int,
    task_id: int,
    depends_on_task_id: int
) -> TaskDependency:

    if task_id == depends_on_task_id:
        raise ValueError("A task cannot depend on itself.")

    task = db.scalar(
        select(Task).where(
            Task.id == task_id,
            Task.user_id == user_id
        )
    )

    prerequisite = db.scalar(
        select(Task).where(
            Task.id == depends_on_task_id,
            Task.user_id == user_id
        )
    )

    if not task or not prerequisite:
        raise ValueError("Task not found for this user.")

    existing = db.scalar(
        select(TaskDependency).where(
            TaskDependency.task_id == task_id,
            TaskDependency.depends_on_task_id == depends_on_task_id
        )
    )

    if existing:
        raise ValueError("Dependency already exists.")

    # Check whether this dependency would create a cycle.
    visited = set()
    stack = [depends_on_task_id]

    while stack:
        current_id = stack.pop()

        if current_id == task_id:
            raise ValueError("Circular dependency is not allowed.")

        if current_id in visited:
            continue

        visited.add(current_id)

        prerequisite_ids = db.scalars(
            select(TaskDependency.depends_on_task_id).where(
                TaskDependency.task_id == current_id
            )
        ).all()

        stack.extend(prerequisite_ids)

    dependency = TaskDependency(
        task_id=task_id,
        depends_on_task_id=depends_on_task_id
    )

    db.add(dependency)
    db.commit()
    db.refresh(dependency)

    return dependency


def remove_dependency(
    db: Session,
    user_id: int,
    task_id: int,
    depends_on_task_id: int
) -> bool:

    task = db.scalar(
        select(Task).where(
            Task.id == task_id,
            Task.user_id == user_id
        )
    )

    if not task:
        raise ValueError("Task not found.")

    dependency = db.scalar(
        select(TaskDependency).where(
            TaskDependency.task_id == task_id,
            TaskDependency.depends_on_task_id == depends_on_task_id
        )
    )

    if not dependency:
        return False

    db.delete(dependency)
    db.commit()

    return True


def get_blocked_tasks(
    db: Session,
    user_id: int
) -> list[Task]:

    tasks = db.scalars(
        select(Task).where(
            Task.user_id == user_id,
            Task.status != "Completed"
        )
    ).all()

    blocked = []

    for task in tasks:
        prerequisites = get_dependencies(
            db, user_id, task.id
        )

        if any(
            prerequisite.status != "Completed"
            for prerequisite in prerequisites
        ):
            blocked.append(task)

    return blocked
