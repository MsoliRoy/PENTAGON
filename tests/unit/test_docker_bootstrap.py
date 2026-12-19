import stat
from pathlib import Path

INIT_SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "infrastructure"
    / "docker"
    / "init-app-role.sh"
)


def test_init_role_script_is_executable() -> None:
    """D-01 regression: the PostgreSQL entrypoint executes (not sources) this file.

    On Docker Desktop's virtiofs mount, bash treats a non-executable bind mount as
    executable, so a lost exec bit makes a fresh deployment fail with
    "bad interpreter: Permission denied" and no application role is created.
    """
    assert INIT_SCRIPT.is_file()
    mode = INIT_SCRIPT.stat().st_mode
    assert mode & stat.S_IXUSR, "init-app-role.sh must be executable by its owner"
    assert mode & stat.S_IXGRP, "init-app-role.sh must be executable by its group"
    assert mode & stat.S_IXOTH, "init-app-role.sh must be executable by others"


def test_init_role_script_bootstraps_the_restricted_application_role() -> None:
    content = INIT_SCRIPT.read_text()
    assert content.startswith("#!/bin/sh\n")
    assert "CREATE ROLE pentagon_app LOGIN PASSWORD" in content
    assert "GRANT CONNECT ON DATABASE pentagon TO pentagon_app" in content
    assert "GRANT USAGE ON SCHEMA public TO pentagon_app" in content
    assert "GRANT SELECT ON TABLES TO pentagon_app" in content
