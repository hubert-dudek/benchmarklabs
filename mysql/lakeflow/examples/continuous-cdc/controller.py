# Databricks notebook source
"""Control one pre-existing continuous pipeline for a single two-hour window."""

import re
import time
from datetime import datetime, timedelta, timezone

UTC = timezone.utc
DURATION = timedelta(hours=2)
GRACE = timedelta(minutes=5)
WAIT_IDLE = timedelta(minutes=2)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parse_start(value):
    start = datetime.strptime(value, "%Y-%m-%dT%H:%M:00Z").replace(tzinfo=UTC)
    require(start.strftime("%Y-%m-%dT%H:%M:00Z") == value, "Use a whole UTC minute ending in :00Z")
    return start


def schedules(start):
    """One start invocation and two separate stop invocations, all date-bounded."""
    early = start - timedelta(minutes=2)
    end = start + DURATION
    launch = f"0 {early.minute} {early.hour} {early.day} {early.month} ? {early.year}"
    # A Quartz minute list cannot carry into the next hour or date.
    if end.minute <= 54:
        triggers = f"0 {end.minute},{end.minute + 5}"
    else:
        triggers = f"0,45 {end.minute}"
    return launch, f"{triggers} {end.hour} {end.day} {end.month} ? {end.year}"


def show_window(start_utc):
    launch, stops = schedules(parse_start(start_utc))
    print(f"export BUNDLE_VAR_start_utc='{start_utc}'")
    print(f"export BUNDLE_VAR_start_cron='{launch}'")
    print(f"export BUNDLE_VAR_stop_cron='{stops}'")


def read_job(client, job_id):
    job = client.jobs.get(job_id=int(job_id))
    require(job.job_id == int(job_id), "Unexpected job identity")
    settings = job.settings
    require(len(settings.tasks or []) == 1, "Expected one controller task")
    task = settings.tasks[0]
    params = task.notebook_task.base_parameters
    action = params["action"]
    require(action in ("start", "stop") and task.task_key == action, "Invalid action")
    for key in ("pilot", "pipeline_id"):
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", params[key]), f"Invalid {key}")
    expected = dict(project="benchmarklabs", method="lakeflow_cdc_control",
                    pilot=params["pilot"], cadence="continuous2h", action=action)
    require(expected.items() <= (settings.tags or {}).items(), "Incorrect controller tags")
    return settings, params


def check_schedule(settings, cron):
    schedule = settings.schedule
    require(schedule and schedule.pause_status and schedule.pause_status.value == "UNPAUSED",
            "Schedule is not armed")
    require(schedule.timezone_id == "UTC" and schedule.quartz_cron_expression == cron,
            "Unexpected controller schedule")


def check_armed(client, settings, params, start):
    launch, stops = schedules(start)
    check_schedule(settings, launch)
    backup, other = read_job(client, params["stop_job_id"])
    check_schedule(backup, stops)
    require(other["action"] == "stop" and backup.max_concurrent_runs >= 2,
            "Both stop invocations must be able to run")
    require(backup.tasks[0].notebook_task.notebook_path == settings.tasks[0].notebook_task.notebook_path,
            "Unexpected stop controller")
    for key in ("pilot", "pipeline_id", "start_utc"):
        require(other[key] == params[key], f"Mismatched stop job {key}")


def control(client, job_id, *, now=lambda: datetime.now(UTC), sleep=time.sleep):
    # Read deployed settings. Run-now overrides cannot supply a different pilot or pipeline.
    settings, params = read_job(client, job_id)
    start = parse_start(params["start_utc"])
    launching = params["action"] == "start"
    due = start if launching else start + DURATION
    delay = due - now()
    require(delay <= GRACE, "More than five minutes early")
    if delay.total_seconds() > 0:
        sleep(delay.total_seconds())
        settings, refreshed = read_job(client, job_id)
        require(refreshed == params, "Controller configuration changed during wait")

    if launching:
        check_armed(client, settings, params, start)
    pipeline_id = params["pipeline_id"]
    pipeline = client.pipelines.get(pipeline_id=pipeline_id)
    require(pipeline.pipeline_id == pipeline_id and pipeline.spec.continuous is True,
            "Pipeline ID or continuous mode mismatch")
    tags = dict(project="benchmarklabs", pilot=params["pilot"],
                method="lakeflow_cdc", cadence="continuous2h")
    require(tags.items() <= (pipeline.spec.tags or {}).items(), "Pipeline ownership mismatch")

    current = now()
    require(current >= due, "Control time has not arrived")
    state = pipeline.state.value
    if launching:
        require(current < start + GRACE, "Start window has expired")
        if state != "IDLE":
            return f"No start issued, state {state}"
        client.pipelines.start_update(pipeline_id=pipeline_id)
        return "Start requested"

    if state == "IDLE":
        return "Already idle"
    if state == "STOPPING":
        client.pipelines.wait_get_pipeline_idle(pipeline_id=pipeline_id, timeout=WAIT_IDLE)
    else:
        client.pipelines.stop_and_wait(pipeline_id=pipeline_id, timeout=WAIT_IDLE)
    return "Confirmed idle"


if __name__ == "__main__":
    from databricks.sdk import WorkspaceClient

    print(control(WorkspaceClient(), dbutils.widgets.get("job_id")))
