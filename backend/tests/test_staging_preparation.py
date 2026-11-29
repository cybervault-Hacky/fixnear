"""Staging template/startup contracts, not container or hosted certification."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
STAGING = ROOT / "deploy" / "staging"


@pytest.mark.parametrize("component", ["backend", "frontend"])
@pytest.mark.parametrize("guard_exit", [0, 2])
def test_container_entrypoint_cannot_serve_after_failed_preflight(
    tmp_path, component, guard_exit
):
    # Stub executable tests shell sequencing only; no real provider/key is fabricated.
    executable = tmp_path / ("python" if component == "backend" else "node")
    executable.write_text('#!/bin/sh\nexit "$STUB_EXIT"\n')
    executable.chmod(0o700)
    marker = tmp_path / "payload-started"
    environment = {
        **os.environ,
        "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
        "STUB_EXIT": str(guard_exit),
        "PAYLOAD_MARKER": str(marker),
    }
    result = subprocess.run(
        [
            "sh",
            str(STAGING / f"{component}-entrypoint.sh"),
            "sh",
            "-c",
            'printf started > "$PAYLOAD_MARKER"',
        ],
        env=environment,
        capture_output=True,
        check=False,
    )
    assert result.returncode == guard_exit
    assert marker.exists() is (guard_exit == 0)


@pytest.mark.parametrize("component", ["backend", "frontend"])
def test_staging_templates_have_no_usable_provider_credentials(component):
    values = {}
    for line in (STAGING / f"{component}.env.example").read_text().splitlines():
        if line and not line.startswith("#"):
            key, value = line.split("=", 1)
            values[key] = value
    assert values["SUPABASE_URL"] == ""
    if component == "backend":
        assert values["DATABASE_URL"] == values["RATE_LIMIT_REDIS_URL"] == ""
        assert values["APP_ENV"] == "production"
        assert (
            values["STORAGE_PROVIDER"] == values["STORAGE_SCANNER_MODE"] == "disabled"
        )
        assert values["STORAGE_CLEANUP_ENABLED"] == "false"
        assert "MOCK_WEBHOOK_TEST_SECRET" not in values
        assert "ALEMBIC_DATABASE_URL" not in values
    else:
        assert values["SUPABASE_ANON_KEY"] == values["FIXNEAR_API_BASE_URL"] == ""
        assert values["NEXT_PUBLIC_MAPTILER_KEY"] == ""
        assert values["NODE_ENV"] == "production"
        assert values["FIXNEAR_TRUST_PROXY_HEADERS"] == "false"
