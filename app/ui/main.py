import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, date, time
from sqlalchemy import select
from app.models.task_dependency import TaskDependency
from app.services.schedule_service import generate_study_schedule

from app.services.task_service import (
    create_task,
    get_tasks,
    update_task,
    delete_task,
)


from app.core.database import SessionLocal, init_db
from app.auth.service import register_user, login_user, AuthenticationError
from app.services.analytics_service import get_progress_analytics
from app.services.course_service import (
    create_course,
    get_courses,
    update_course,
    delete_course,
)

from app.services.conflict_service import (
    detect_deadline_conflicts,
    analyze_daily_workload,
    get_workload_conflicts,
)

st.set_page_config(
    page_title="Academic Workload Planner",
    page_icon="📚",
    layout="wide"
)

st.markdown("""
<style>
.block-container { padding-top: 2rem; }
[data-testid="stMetric"] {
    background: #f4f6fa;
    padding: 18px;
    border-radius: 12px;
    border: 1px solid #e5e9f0;
}
</style>
""", unsafe_allow_html=True)


def authenticate():
    init_db()

    if "user_id" in st.session_state:
        return True

    st.title("Academic Workload Planner")
    st.caption("Your personal academic planning workspace")

    login_tab, register_tab = st.tabs(["Login", "Create Account"])

    with login_tab:
        with st.form("login_form"):
            email = st.text_input("Email Address")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login")

            if submitted:
                db = SessionLocal()
                try:
                    result = login_user(db, email, password)
                    st.session_state.user_id = result["user_id"]
                    st.session_state.full_name = result["full_name"]
                    st.session_state.access_token = result["access_token"]
                    st.rerun()
                except AuthenticationError as error:
                    st.error(str(error))
                finally:
                    db.close()

    with register_tab:
        with st.form("register_form"):
            name = st.text_input("Full Name")
            email = st.text_input("Email Address")
            password = st.text_input("Password", type="password")
            confirm = st.text_input("Confirm Password", type="password")
            submitted = st.form_submit_button("Create Account")

            if submitted:
                if password != confirm:
                    st.error("Passwords do not match.")
                else:
                    db = SessionLocal()
                    try:
                        user = register_user(db, name, email, password)
                        result = login_user(db, email, password)
                        st.session_state.user_id = user.id
                        st.session_state.full_name = user.full_name
                        st.session_state.access_token = result["access_token"]
                        st.rerun()
                    except (ValueError, AuthenticationError) as error:
                        st.error(str(error))
                    finally:
                        db.close()

    return False


def show_dashboard():
    db = SessionLocal()
    try:
        data = get_progress_analytics(db, st.session_state.user_id)
    finally:
        db.close()

    st.title("Academic Workload Planner")
    st.caption(f'Welcome back, {st.session_state.full_name}')

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Courses", data["total_courses"])
    c2.metric("Total Tasks", data["total_tasks"])
    c3.metric("Completed", data["completed_tasks"])
    c4.metric("Overall Progress", f'{data["completion_percentage"]}%')

    st.divider()
    left, right = st.columns(2)

    with left:
        st.subheader("Task Status")
        st.metric("Pending Tasks", data["pending_tasks"])
        st.metric("In Progress", data["in_progress_tasks"])

    with right:
        st.subheader("Active Task Priorities")
        for priority, count in data["priority_distribution"].items():
            st.write(f"**{priority}:** {count}")

    st.divider()
    st.subheader("Course Progress")

    if data["course_progress"]:
        st.dataframe(data["course_progress"], use_container_width=True)
    else:
        st.info("No courses added yet.")

    st.subheader("Upcoming Deadlines")

    if data["upcoming_deadlines"]:
        st.dataframe(data["upcoming_deadlines"], use_container_width=True)
    else:
        st.success("No upcoming deadlines.")


def show_courses():
    user_id = st.session_state.user_id

    st.title("Course Management")
    st.caption("Add, view, update and manage your academic courses.")


    db = SessionLocal()
    try:
        courses = get_courses(db, user_id)
    finally:
        db.close()

    st.metric("Total Registered Courses", len(courses))

    add_tab, view_tab, edit_tab, delete_tab = st.tabs(
        ["Add Course", "View Courses", "Edit Course", "Delete Course"]
    )

    with add_tab:
        st.subheader("Add a New Course")

        with st.form("add_course_form"):
            code = st.text_input("Course Code", placeholder="CSC3109")
            name = st.text_input("Course Name", placeholder="Introduction to Software Engineering")
            credits = st.number_input("Credit Hours", min_value=1, max_value=6, value=3)
            semester = st.text_input("Semester", placeholder="BSCS 5 A")
            instructor = st.text_input("Instructor (Optional)")

            submitted = st.form_submit_button("Save Course")

            if submitted:
                db = SessionLocal()
                try:
                    course = create_course(
                        db,
                        user_id,
                        code,
                        name,
                        int(credits),
                        semester,
                        instructor or None,
                    )
                    st.session_state["course_success"] = (
                        f"Course {course.course_code} - "
                        f"{course.course_name} added successfully!"
                    )
                except ValueError as error:
                    st.session_state["course_error"] = str(error)
                finally:
                    db.close()

                st.rerun()

        if "course_success" in st.session_state:
            st.success(st.session_state.pop("course_success"))

        if "course_error" in st.session_state:
            st.error(st.session_state.pop("course_error"))

    with view_tab:
        st.subheader("Your Courses")

        if courses:
            rows = [
                {
                    "ID": c.id,
                    "Course Code": c.course_code,
                    "Course Name": c.course_name,
                    "Credit Hours": c.credit_hours,
                    "Semester": c.semester,
                    "Instructor": c.instructor or "Not specified",
                }
                for c in courses
            ]
            st.dataframe(rows, use_container_width=True, hide_index=True)
        else:
            st.info("No courses available. Add your first course.")

    with edit_tab:
        st.subheader("Update Course Information")

        if courses:
            course_options = {
                f"{c.course_code} - {c.course_name}": c.id
                for c in courses
            }

            selected = st.selectbox(
                "Select Course",
                list(course_options.keys()),
                key="edit_course_select",
            )
            course_id = course_options[selected]
            selected_course = next(c for c in courses if c.id == course_id)

            with st.form("edit_course_form"):
                new_code = st.text_input(
                    "Course Code",
                    value=selected_course.course_code,
                )
                new_name = st.text_input(
                    "Course Name",
                    value=selected_course.course_name,
                )
                new_credits = st.number_input(
                    "Credit Hours",
                    min_value=1,
                    max_value=6,
                    value=selected_course.credit_hours,
                )
                new_semester = st.text_input(
                    "Semester",
                    value=selected_course.semester,
                )
                new_instructor = st.text_input(
                    "Instructor",
                    value=selected_course.instructor or "",
                )

                submitted = st.form_submit_button("Update Course")

                if submitted:
                    db = SessionLocal()
                    try:
                        update_course(
                            db,
                            user_id,
                            course_id,
                            course_code=new_code,
                            course_name=new_name,
                            credit_hours=int(new_credits),
                            semester=new_semester,
                            instructor=new_instructor or None,
                        )
                        st.success("Course updated successfully!")
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
                    finally:
                        db.close()
        else:
            st.info("Add a course before using this section.")

    with delete_tab:
        st.subheader("Delete Course")

        if courses:
            delete_options = {
                f"{c.course_code} - {c.course_name}": c.id
                for c in courses
            }

            selected_delete = st.selectbox(
                "Select Course to Delete",
                list(delete_options.keys()),
                key="delete_course_select",
            )

            st.warning(
                "Deleting a course that has associated tasks may be blocked "
                "by database relationships."
            )

            confirm = st.checkbox("I confirm that I want to delete this course.")

            if st.button("Delete Selected Course", type="primary"):
                if not confirm:
                    st.error("Please confirm before deleting.")
                else:
                    db = SessionLocal()
                    try:
                        success = delete_course(
                            db,
                            user_id,
                            delete_options[selected_delete],
                        )
                        if success:
                            st.success("Course deleted successfully!")
                            st.rerun()
                        else:
                            st.error("Course not found.")
                    except Exception as error:
                        db.rollback()
                        st.error(
                            "Course could not be deleted. It may have "
                            "associated tasks. Details: " + str(error)
                        )
                    finally:
                        db.close()
        else:
            st.info("There are no courses to delete.")




def show_tasks():
    user_id = st.session_state.user_id

    st.title("Task Management")
    st.caption("Create, view, update and manage your academic tasks.")


    db = SessionLocal()
    try:
        courses = get_courses(db, user_id)
        tasks = get_tasks(db, user_id)
    finally:
        db.close()

    st.metric("Total Tasks", len(tasks))

    add_tab, view_tab, edit_tab, delete_tab = st.tabs(
        ["Add Task", "View Tasks", "Edit Task", "Delete Task"]
    )

    course_options = {
        f"{c.course_code} - {c.course_name}": c.id
        for c in courses
    }

    with add_tab:
        st.subheader("Create a New Task")

        if not courses:
            st.warning("Please add a course before creating a task.")
        else:
            with st.form("add_task_form"):
                selected_course = st.selectbox(
                    "Select Course", list(course_options.keys())
                )
                title = st.text_input("Task Title")
                task_type = st.selectbox(
                    "Task Type",
                    ["Assignment", "Quiz", "Exam", "Project", "Other"],
                )
                description = st.text_area("Description (Optional)")

                col1, col2 = st.columns(2)

                with col1:
                    priority = st.selectbox(
                        "Priority", ["Low", "Medium", "High"], index=1
                    )
                    due_date = st.date_input("Due Date", value=date.today())

                with col2:
                    status = st.selectbox(
                        "Status", ["Pending", "In Progress", "Completed"]
                    )
                    due_time = st.time_input(
                        "Due Time", value=time(23, 59)
                    )

                estimated_hours = st.number_input(
                    "Estimated Hours", min_value=1, max_value=500, value=2
                )

                submitted = st.form_submit_button(
                    "Save Task", use_container_width=True
                )

                if submitted:
                    db = SessionLocal()
                    try:
                        task = create_task(
                            db=db,
                            user_id=user_id,
                            course_id=course_options[selected_course],
                            title=title,
                            task_type=task_type,
                            due_date=datetime.combine(due_date, due_time),
                            estimated_hours=int(estimated_hours),
                            description=description or None,
                            priority=priority,
                            status=status,
                        )
                        st.session_state["add_task_success"] = (
                            f"Task '{task.title}' added successfully!"
                        )
                    except ValueError as error:
                        st.session_state["add_task_error"] = str(error)
                    finally:
                        db.close()
                    st.rerun()

        # Add Task notifications
        if "add_task_success" in st.session_state:
            st.success(st.session_state.pop("add_task_success"))
        if "add_task_error" in st.session_state:
            st.error(st.session_state.pop("add_task_error"))

    with view_tab:
        st.subheader("Your Tasks")

        if tasks:
            course_names = {
                c.id: f"{c.course_code} - {c.course_name}"
                for c in courses
            }

            rows = [
                {
                    "ID": t.id,
                    "Task": t.title,
                    "Course": course_names.get(t.course_id, "Unknown"),
                    "Type": t.task_type,
                    "Priority": t.priority,
                    "Status": t.status,
                    "Due Date": t.due_date.strftime("%d %b %Y, %I:%M %p"),
                    "Estimated Hours": t.estimated_hours,
                }
                for t in tasks
            ]
            st.dataframe(rows, use_container_width=True, hide_index=True)
        else:
            st.info("No tasks available. Add your first task.")

    with edit_tab:
        st.subheader("Update Task")

        if tasks and courses:
            task_options = {
                f"{t.title} (ID: {t.id})": t.id for t in tasks
            }
            selected_label = st.selectbox(
                "Select Task", list(task_options.keys()),
                key="edit_task_select",
            )
            task_id = task_options[selected_label]
            selected_task = next(t for t in tasks if t.id == task_id)

            course_labels = list(course_options.keys())
            current_course = next(
                (
                    label for label, cid in course_options.items()
                    if cid == selected_task.course_id
                ),
                course_labels[0],
            )

            with st.form("edit_task_form"):
                new_course = st.selectbox(
                    "Course", course_labels,
                    index=course_labels.index(current_course),
                )
                new_title = st.text_input(
                    "Task Title", value=selected_task.title
                )
                types = ["Assignment", "Quiz", "Exam", "Project", "Other"]
                new_type = st.selectbox(
                    "Task Type", types, index=types.index(selected_task.task_type)
                )
                new_description = st.text_area(
                    "Description", value=selected_task.description or ""
                )
                priorities = ["Low", "Medium", "High"]
                statuses = ["Pending", "In Progress", "Completed"]

                col1, col2 = st.columns(2)
                with col1:
                    new_priority = st.selectbox(
                        "Priority", priorities,
                        index=priorities.index(selected_task.priority),
                    )
                    new_date = st.date_input(
                        "Due Date", value=selected_task.due_date.date()
                    )
                with col2:
                    new_status = st.selectbox(
                        "Status", statuses,
                        index=statuses.index(selected_task.status),
                    )
                    new_time = st.time_input(
                        "Due Time", value=selected_task.due_date.time()
                    )

                new_hours = st.number_input(
                    "Estimated Hours", min_value=1, max_value=500,
                    value=selected_task.estimated_hours,
                )

                submitted = st.form_submit_button(
                    "Update Task", use_container_width=True
                )

                if submitted:
                    db = SessionLocal()
                    try:
                        update_task(
                            db, user_id, task_id,
                            course_id=course_options[new_course],
                            title=new_title,
                            task_type=new_type,
                            description=new_description or None,
                            priority=new_priority,
                            status=new_status,
                            due_date=datetime.combine(new_date, new_time),
                            estimated_hours=int(new_hours),
                        )
                        st.session_state["edit_task_success"] = (
                            "Task updated successfully!"
                        )
                    except ValueError as error:
                        st.session_state["edit_task_error"] = str(error)
                    finally:
                        db.close()
                    st.rerun()
        else:
            st.info("Add a course and a task before editing.")

        # Edit Task notifications
        if "edit_task_success" in st.session_state:
            st.success(st.session_state.pop("edit_task_success"))
        if "edit_task_error" in st.session_state:
            st.error(st.session_state.pop("edit_task_error"))

    with delete_tab:
        st.subheader("Delete Task")

        if tasks:
            delete_options = {
                f"{t.title} (ID: {t.id})": t.id for t in tasks
            }
            selected = st.selectbox(
                "Select Task", list(delete_options.keys()),
                key="delete_task_select",
            )
            confirm = st.checkbox(
                "I confirm that I want to delete this task.",
                key="confirm_task_delete",
            )

            if st.button("Delete Selected Task", type="primary"):
                if not confirm:
                    st.error("Please confirm before deleting.")
                else:
                    db = SessionLocal()
                    try:
                        success = delete_task(
                            db, user_id, delete_options[selected]
                        )
                        if success:
                            st.session_state["delete_task_success"] = (
                                "Task deleted successfully!"
                            )
                        else:
                            st.session_state["delete_task_error"] = (
                                "Task not found."
                            )
                    except Exception as error:
                        db.rollback()
                        st.session_state["delete_task_error"] = str(error)
                    finally:
                        db.close()
                    st.rerun()
        else:
            st.info("There are no tasks to delete.")

        # Delete Task notifications
        if "delete_task_success" in st.session_state:
            st.success(st.session_state.pop("delete_task_success"))
        if "delete_task_error" in st.session_state:
            st.error(st.session_state.pop("delete_task_error"))



def show_study_schedule():
    st.title("Automatic Study Schedule")
    st.caption(
        "Generate a personalized study plan based on deadlines, "
        "task priorities and task dependencies."
    )

    daily_limit = st.slider(
        "Maximum study hours per day",
        min_value=1,
        max_value=12,
        value=6,
        step=1
    )

    start_date = st.date_input(
        "Schedule starting date",
        value=date.today()
    )

    if st.button(
        "Generate Study Schedule",
        type="primary",
        use_container_width=True
    ):
        db = SessionLocal()

        try:
            user_id = st.session_state.user_id
            tasks = get_tasks(db, user_id)

            if not tasks:
                st.session_state.pop(
                    "generated_study_schedule", None
                )
                st.warning(
                    "No tasks found. Please create tasks first."
                )
            else:
                task_ids = [task.id for task in tasks]

                dependencies = db.scalars(
                    select(TaskDependency).where(
                        TaskDependency.task_id.in_(task_ids),
                        TaskDependency.depends_on_task_id.in_(task_ids)
                    )
                ).all()

                result = generate_study_schedule(
                    tasks=tasks,
                    daily_limit=daily_limit,
                    start_date=start_date,
                    dependencies=dependencies
                )

                st.session_state[
                    "generated_study_schedule"
                ] = result

                st.success("Study schedule generated successfully!")

        except Exception as error:
            st.error(f"Could not generate schedule: {error}")

        finally:
            db.close()

    result = st.session_state.get("generated_study_schedule")

    if not result:
        st.info(
            "Select your daily study limit and starting date, "
            "then click Generate Study Schedule."
        )
        return

    st.divider()
    st.subheader("Schedule Overview")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "Total Scheduled Hours",
            f"{result['total_hours']} hrs"
        )

    with col2:
        st.metric(
            "Daily Study Limit",
            f"{result['daily_limit']} hrs"
        )

    with col3:
        st.metric(
            "Scheduled Sessions",
            len(result["schedule"])
        )

    st.divider()
    st.subheader("Daily Study Plan")

    if result["schedule"]:
        st.dataframe(
            result["schedule"],
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info(
            "No tasks could be scheduled for the selected period."
        )

    st.subheader("Unscheduled Tasks")

    if result["unscheduled"]:
        st.warning(
            f"{len(result['unscheduled'])} task(s) could not "
            "be scheduled."
        )
        st.dataframe(
            result["unscheduled"],
            use_container_width=True,
            hide_index=True
        )
    else:
        st.success("All eligible tasks have been scheduled.")

    st.subheader("Blocked Tasks")

    if result["blocked_tasks"]:
        st.warning(
            "These tasks are waiting for their prerequisites."
        )
        st.dataframe(
            result["blocked_tasks"],
            use_container_width=True,
            hide_index=True
        )
    else:
        st.success("No blocked tasks found.")




def show_workload_analysis():
    st.title("Workload Analysis")
    st.caption(
        "Analyze pending study hours, deadline conflicts "
        "and overloaded deadline dates."
    )

    daily_limit = st.slider(
        "Maximum study hours per day",
        min_value=1,
        max_value=12,
        value=6,
        step=1
    )

    db = SessionLocal()

    try:
        user_id = st.session_state.user_id
        tasks = get_tasks(db, user_id)

        active_tasks = [
            task for task in tasks
            if task.status != "Completed"
        ]

        total_hours = sum(
            task.estimated_hours for task in active_tasks
        )

        daily_analysis = analyze_daily_workload(
            active_tasks,
            daily_limit=daily_limit
        )

        deadline_conflicts = detect_deadline_conflicts(
            active_tasks
        )

        workload_conflicts = get_workload_conflicts(
            active_tasks,
            daily_limit=daily_limit
        )

        overloaded_days = sum(
            1 for day in daily_analysis
            if day["overloaded"]
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Pending Tasks", len(active_tasks))
        col2.metric("Pending Study Hours", f"{total_hours} hrs")
        col3.metric("Overloaded Days", overloaded_days)
        col4.metric("Deadline Conflicts", len(deadline_conflicts))

        st.divider()
        st.subheader("Daily Workload Breakdown")

        if daily_analysis:
            st.dataframe(
                daily_analysis,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No pending workload found.")

        st.subheader("Workload Overload Alerts")

        if workload_conflicts:
            for conflict in workload_conflicts:
                st.warning(
                    f"{conflict['date']}: {conflict['message']}"
                )
        else:
            st.success(
                "No overloaded deadline dates found "
                "with the selected daily limit."
            )

        st.divider()
        st.subheader("Multiple Deadline Conflicts")

        if deadline_conflicts:
            for conflict in deadline_conflicts:
                with st.expander(
                    f"{conflict['date']} ? "
                    f"{conflict['task_count']} tasks"
                ):
                    st.write(conflict["message"])
                    for task_title in conflict["tasks"]:
                        st.write(f"? {task_title}")
        else:
            st.success("No multiple-deadline conflicts found.")

        st.divider()
        st.subheader("Upcoming Deadlines")

        upcoming_tasks = sorted(
            [
                task for task in active_tasks
                if task.due_date.date() >= date.today()
            ],
            key=lambda task: task.due_date
        )

        if upcoming_tasks:
            upcoming_data = [
                {
                    "Task": task.title,
                    "Type": task.task_type,
                    "Priority": task.priority,
                    "Due Date": task.due_date.strftime(
                        "%Y-%m-%d %H:%M"
                    ),
                    "Estimated Hours": task.estimated_hours,
                    "Status": task.status
                }
                for task in upcoming_tasks
            ]

            st.dataframe(
                upcoming_data,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No upcoming deadlines found.")

    except Exception as error:
        st.error(f"Could not analyze workload: {error}")

    finally:
        db.close()






def show_analytics():
    st.title("Academic Analytics")
    st.caption(
        "A detailed overview of your academic performance "
        "and workload progress."
    )

    db = SessionLocal()

    try:
        user_id = st.session_state.user_id
        data = get_progress_analytics(db, user_id)

        total = data["total_tasks"]
        completed = data["completed_tasks"]
        pending = data["pending_tasks"]
        in_progress = data["in_progress_tasks"]
        completion = data["completion_percentage"]

        # Dashboard metrics
        st.subheader("Performance Overview")

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Total Courses", data["total_courses"])
        col2.metric("Total Tasks", total)
        col3.metric("Completed", completed)
        col4.metric("Completion Rate", f"{completion:.1f}%")

        st.divider()

        # Task completion donut
        st.subheader("Task Completion")

        chart_col, detail_col = st.columns([1.5, 1])

        with chart_col:
            remaining = max(0, total - completed)

            fig_completion = go.Figure(
                data=[
                    go.Pie(
                        labels=["Completed", "Remaining"],
                        values=[completed, remaining],
                        hole=0.72,
                        sort=False,
                        marker=dict(
                            colors=["#2563EB", "#E8EDF5"],
                            line=dict(color="#FFFFFF", width=4)
                        ),
                        textinfo="percent",
                        textposition="inside",
                        hovertemplate=(
                            "<b>%{label}</b><br>"
                            "Tasks: %{value}<br>"
                            "Share: %{percent}"
                            "<extra></extra>"
                        )
                    )
                ]
            )

            fig_completion.update_layout(
                height=330,
                margin=dict(t=20, b=20, l=20, r=20),
                showlegend=True,
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=-0.08,
                    xanchor="center",
                    x=0.5
                ),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(
                    family="Arial",
                    size=13,
                    color="#334155"
                ),
                annotations=[
                    dict(
                        text=f"<b>{completion:.1f}%</b>",
                        x=0.5,
                        y=0.5,
                        font=dict(size=27, color="#172554"),
                        showarrow=False
                    )
                ]
            )

            st.plotly_chart(
                fig_completion,
                use_container_width=True,
                config={"displayModeBar": False, "responsive": True}
            )

        with detail_col:
            st.markdown("#### Completion Summary")

            st.metric("Completed Tasks", completed)
            st.metric("Pending Tasks", pending)
            st.metric("In Progress", in_progress)

            st.progress(completion / 100 if total else 0)

            st.caption(
                "Completion rate represents the percentage "
                "of all tasks marked Completed."
            )

        st.divider()

        # Course performance
        st.subheader("Course-wise Performance")

        courses = data["course_progress"]

        if courses:
            course_data = sorted(
                courses,
                key=lambda item: item["completion_percentage"]
            )

            fig_courses = go.Figure(
                go.Bar(
                    x=[
                        item["completion_percentage"]
                        for item in course_data
                    ],
                    y=[
                        item["course_code"]
                        for item in course_data
                    ],
                    orientation="h",
                    marker=dict(
                        color=[
                            item["completion_percentage"]
                            for item in course_data
                        ],
                        colorscale=[
                            [0, "#BFDBFE"],
                            [0.5, "#3B82F6"],
                            [1, "#1E3A8A"]
                        ],
                        cmin=0,
                        cmax=100,
                        line=dict(width=0)
                    ),
                    text=[
                        f"{item['completion_percentage']:.1f}%"
                        for item in course_data
                    ],
                    textposition="outside",
                    cliponaxis=False,
                    customdata=[
                        [
                            item["course_name"],
                            item["completed_tasks"],
                            item["total_tasks"]
                        ]
                        for item in course_data
                    ],
                    hovertemplate=(
                        "<b>%{customdata[0]}</b><br>"
                        "Course: %{y}<br>"
                        "Completed: %{customdata[1]}<br>"
                        "Total tasks: %{customdata[2]}<br>"
                        "Progress: %{x:.1f}%"
                        "<extra></extra>"
                    )
                )
            )

            fig_courses.update_layout(
                height=max(300, 85 * len(course_data)),
                margin=dict(t=25, b=35, l=25, r=65),
                xaxis=dict(
                    title="Completion Percentage",
                    range=[0, 110],
                    ticksuffix="%",
                    showgrid=True,
                    gridcolor="#E8EDF5",
                    zeroline=False
                ),
                yaxis=dict(
                    title="",
                    automargin=True,
                    showgrid=False
                ),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(
                    family="Arial",
                    size=13,
                    color="#334155"
                ),
                showlegend=False
            )

            st.plotly_chart(
                fig_courses,
                use_container_width=True,
                config={"displayModeBar": False, "responsive": True}
            )

            with st.expander("View detailed course statistics"):
                st.dataframe(
                    courses,
                    use_container_width=True,
                    hide_index=True
                )
        else:
            st.info("Add courses to see course-wise performance.")

        st.divider()

        # Priority distribution
        st.subheader("Active Task Priority Distribution")

        priority = data["priority_distribution"]

        priority_col, priority_details = st.columns([1.5, 1])

        with priority_col:
            priority_labels = ["High", "Medium", "Low"]
            priority_values = [
                priority.get("High", 0),
                priority.get("Medium", 0),
                priority.get("Low", 0)
            ]

            fig_priority = go.Figure(
                data=[
                    go.Pie(
                        labels=priority_labels,
                        values=priority_values,
                        hole=0.65,
                        sort=False,
                        marker=dict(
                            colors=["#DC2626", "#F59E0B", "#16A34A"],
                            line=dict(color="#FFFFFF", width=4)
                        ),
                        textinfo="label+percent",
                        hovertemplate=(
                            "<b>%{label} Priority</b><br>"
                            "Tasks: %{value}<br>"
                            "Share: %{percent}"
                            "<extra></extra>"
                        )
                    )
                ]
            )

            fig_priority.update_layout(
                height=340,
                margin=dict(t=20, b=20, l=20, r=20),
                showlegend=False,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(
                    family="Arial",
                    size=13,
                    color="#334155"
                )
            )

            st.plotly_chart(
                fig_priority,
                use_container_width=True,
                config={"displayModeBar": False, "responsive": True}
            )

        with priority_details:
            st.markdown("#### Priority Breakdown")

            st.metric("High Priority", priority.get("High", 0))
            st.metric("Medium Priority", priority.get("Medium", 0))
            st.metric("Low Priority", priority.get("Low", 0))

            st.caption(
                "Only active tasks are included in this distribution."
            )

        st.divider()

        # Upcoming deadlines
        st.subheader("Upcoming Deadlines")

        deadlines = data["upcoming_deadlines"]

        if deadlines:
            deadline_data = [
                {
                    "Task": item["task_title"],
                    "Priority": item["priority"],
                    "Due Date": item["due_date"],
                    "Status": item["status"]
                }
                for item in deadlines
            ]

            st.dataframe(
                deadline_data,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.success("You have no upcoming deadlines.")

    except Exception as error:
        st.error(f"Could not load analytics: {error}")

    finally:
        db.close()



def main():
    if not authenticate():
        return

    st.sidebar.title("Academic Planner")
    st.sidebar.write(f'Logged in: **{st.session_state.full_name}**')

    page = st.sidebar.radio(
        "Navigation",
        [
            "Dashboard",
            "Courses",
            "Tasks",
            "Study Schedule",
            "Workload Analysis",
            "Analytics",
        ]
    )

    if st.sidebar.button("Logout", use_container_width=True):
        for key in ["user_id", "full_name", "access_token"]:
            st.session_state.pop(key, None)
        st.rerun()

    if page == "Dashboard":
        show_dashboard()
    elif page == "Courses":
        show_courses()
    elif page == "Tasks":
        show_tasks()
    elif page == "Study Schedule":
        show_study_schedule()
    elif page == "Workload Analysis":
        show_workload_analysis()
    elif page == "Analytics":
        show_analytics()
    else:
        st.title(page)
        st.info("This module will be implemented in the next development step.")


if __name__ == "__main__":
    main()
