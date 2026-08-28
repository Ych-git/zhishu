import os
from pathlib import Path
import subprocess
import sys

from sqlalchemy import create_engine, inspect


def test_empty_database_upgrades_to_head(tmp_path):
    backend_dir = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "fresh.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_path.as_posix()}"

    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=backend_dir,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    tables = set(inspect(create_engine(f"sqlite:///{db_path.as_posix()}")).get_table_names())
    assert {
        "sys_user", "service_ticket", "outbox_event", "knowledge_candidate",
        "celery_task_execution",
    } <= tables

    subprocess.run(
        [sys.executable, "-m", "alembic", "check"],
        cwd=backend_dir,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
