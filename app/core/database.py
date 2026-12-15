import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text, DateTime
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///database/academic_planner.db"
)

Path("database").mkdir(parents=True, exist_ok=True)

connect_args = {}

if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    echo=False
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)


class Base(DeclarativeBase):
    pass


def init_db():
    import app.models

    Base.metadata.create_all(bind=engine)

    # create_all does not add columns to existing tables.
    # Add completed_at safely without deleting existing task records.
    inspector = inspect(engine)
    if "tasks" in inspector.get_table_names():
        columns = {
            column["name"]
            for column in inspector.get_columns("tasks")
        }

        if "completed_at" not in columns:
            column_type = DateTime().compile(dialect=engine.dialect)
            with engine.begin() as connection:
                connection.execute(
                    text(
                        f"ALTER TABLE tasks "
                        f"ADD COLUMN completed_at {column_type}"
                    )
                )

    return list(Base.metadata.tables.keys())
