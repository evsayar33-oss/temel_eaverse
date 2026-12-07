"""Recover a missed scheduled observation without rewriting existing state."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import subprocess

from health import check_state

ACTIVE = {"requested", "queued", "in_progress", "pending", "waiting"}
RECOVERY_AFTER = timedelta(hours=5)  # Four-hour observation interval plus one-hour grace.
COOLDOWN = timedelta(hours=4)     # No more often than one ordinary scheduled slot.


def timestamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timezone missing")
    return dt


def should_dispatch(path, runs, now):
    ok, errors = check_state(str(path), now=now)
    # Do not wait for the ten-hour health failure before recovering a missed slot.
    # Malformed, offline, future-dated or structurally invalid evidence is not a missed cron.
    if not ok and (len(errors) != 1 or not errors[0].startswith("Son gerçek gözlem 10 saatten eski")):
        return False
    try:
        record = json.loads(Path(path).read_text())
        metadata = record["metadata"]
        if not metadata.get("fusion_version") or metadata.get("offline") is not False:
            return False
        observed = timestamp(metadata["observed_at"])
        if now - observed <= RECOVERY_AFTER or not runs:
            return False
        for run in runs:
            if run["status"] in ACTIVE:
                return False
            since = now - timestamp(run["created_at"])
            if since < COOLDOWN:
                return False
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        return False
    return True


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    workflow = "observe.yml"
    command = ["gh", "api", f"repos/{repo}/actions/workflows/{workflow}/runs?branch=main&per_page=30"]
    data = json.loads(subprocess.check_output(command, text=True, timeout=30))
    if not should_dispatch("state/latest.json", data["workflow_runs"], datetime.now(timezone.utc)):
        print("OBSERVATION_RECOVERY_NOT_DUE_OR_NOT_SAFE")
        return
    subprocess.run(["gh", "workflow", "run", workflow, "--repo", repo, "--ref", "main"],
                   check=True, timeout=30)
    print("OBSERVATION_RECOVERY_REQUESTED_NOT_VERIFIED")


if __name__ == "__main__":
    main()
