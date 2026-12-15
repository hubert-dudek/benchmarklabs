"""Offline contract checks. The SDK and a workspace are never used."""

import unittest
from datetime import timedelta
from types import SimpleNamespace as Record
from unittest.mock import Mock

from controller import DURATION, GRACE, WAIT_IDLE, control, parse_start, schedules


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.stamp = "2026-12-16T16:00:00Z"
        self.start = self.clock = parse_start(self.stamp)
        self.end = self.start + DURATION
        self.client = Mock()
        self.params = dict(pipeline_id="test-pipeline", pilot="single-pilot", start_utc=self.stamp)
        self.tags = dict(project="benchmarklabs", pilot="single-pilot", cadence="continuous2h")
        self.pipeline = Record(
            pipeline_id=self.params["pipeline_id"], state=Record(value="IDLE"),
            spec=Record(continuous=True, tags=dict(self.tags, method="lakeflow_cdc")),
        )
        self.client.pipelines.get.return_value = self.pipeline
        self.jobs = {}
        for job_id, action, cron in zip((1, 2), ("start", "stop"), schedules(self.start)):
            args = dict(self.params, action=action)
            if action == "start":
                args["stop_job_id"] = "2"
            notebook = Record(base_parameters=args, notebook_path="/controller")
            settings = Record(
                tags=dict(self.tags, method="lakeflow_cdc_control", action=action),
                schedule=Record(pause_status=Record(value="UNPAUSED"), timezone_id="UTC",
                                quartz_cron_expression=cron),
                tasks=[Record(task_key=action, notebook_task=notebook)],
                max_concurrent_runs=job_id,
            )
            self.jobs[job_id] = Record(job_id=job_id, settings=settings)
        self.client.jobs.get.side_effect = lambda job_id: self.jobs[job_id]

    def advance(self, seconds):
        self.clock += timedelta(seconds=seconds)

    def invoke(self, job_id, sleep=None):
        return control(self.client, job_id, now=lambda: self.clock, sleep=sleep or self.advance)

    def no_writes(self):
        self.client.pipelines.start_update.assert_not_called()
        self.client.pipelines.stop_and_wait.assert_not_called()

    def test_calendar_boundaries(self):
        self.assertEqual(schedules(self.start), ("0 58 15 16 12 ? 2026", "0 0,5 18 16 12 ? 2026"))
        self.assertEqual(schedules(parse_start("2027-01-01T00:01:00Z")),
                         ("0 59 23 31 12 ? 2026", "0 1,6 2 1 1 ? 2027"))
        self.assertEqual(schedules(parse_start("2026-12-31T23:59:00Z"))[1],
                         "0,45 59 1 1 1 ? 2027")
        for invalid in ("2027-01-01", "2027-01-01T00:00:30Z", "2027-01-01T00:00:00+02:00"):
            with self.assertRaises(ValueError):
                parse_start(invalid)

    def test_wait_then_start(self):
        self.clock -= GRACE
        self.invoke(1)
        self.assertEqual(self.clock, self.start)
        self.client.pipelines.start_update.assert_called_once_with(pipeline_id="test-pipeline")

    def test_refuse_too_early_or_expired(self):
        for job, stamp in ((1, self.start - GRACE - timedelta(seconds=1)),
                           (2, self.end - GRACE - timedelta(seconds=1)),
                           (1, self.start + GRACE)):
            self.clock = stamp
            with self.assertRaises(ValueError):
                self.invoke(job)
        self.no_writes()

    def test_refuse_start_if_stops_not_armed(self):
        stop = self.jobs[2].settings
        for obj, key, bad in (
            (stop.schedule.pause_status, "value", "PAUSED"),
            (stop.schedule, "quartz_cron_expression", "0 0 18 16 12 ? 2026"),
            (stop.schedule, "timezone_id", "Europe/Berlin"),
            (stop, "max_concurrent_runs", 1),
            (stop.tasks[0].notebook_task, "notebook_path", "/different"),
        ):
            previous = getattr(obj, key)
            setattr(obj, key, bad)
            with self.assertRaises(ValueError):
                self.invoke(1)
            setattr(obj, key, previous)
        stop.tasks[0].notebook_task.base_parameters["pipeline_id"] = "different"
        with self.assertRaises(ValueError):
            self.invoke(1)
        self.no_writes()

    def test_pause_while_waiting(self):
        self.clock -= timedelta(minutes=1)

        def pause(seconds):
            self.jobs[1].settings.schedule.pause_status.value = "PAUSED"
            self.advance(seconds)

        with self.assertRaises(ValueError):
            self.invoke(1, sleep=pause)
        self.no_writes()

    def test_check_pipeline_before_both_actions(self):
        for job_id, stamp, state in ((1, self.start, "IDLE"), (2, self.end, "RUNNING")):
            self.clock, self.pipeline.state.value = stamp, state
            for key in list(self.pipeline.spec.tags):
                original = self.pipeline.spec.tags.pop(key)
                with self.assertRaises(ValueError):
                    self.invoke(job_id)
                self.pipeline.spec.tags[key] = original
            self.pipeline.spec.continuous = False
            with self.assertRaises(ValueError):
                self.invoke(job_id)
            self.pipeline.spec.continuous = True
            self.pipeline.pipeline_id = "another-pipeline"
            with self.assertRaises(ValueError):
                self.invoke(job_id)
            self.pipeline.pipeline_id = self.params["pipeline_id"]
        self.no_writes()

    def test_no_start_for_busy_pipeline(self):
        self.pipeline.state.value = "RUNNING"
        self.invoke(1)
        self.no_writes()

    def test_stop_and_backup(self):
        self.clock = self.end - timedelta(minutes=4)
        self.pipeline.state.value = "RUNNING"
        self.invoke(2)
        self.assertEqual(self.clock, self.end)
        self.client.pipelines.stop_and_wait.assert_called_once_with(
            pipeline_id="test-pipeline", timeout=WAIT_IDLE)
        self.advance(300)
        self.pipeline.state.value = "IDLE"
        self.invoke(2)
        self.assertEqual(self.client.pipelines.stop_and_wait.call_count, 1)

    def test_backup_if_primary_failed_or_still_stopping(self):
        self.clock = self.end + GRACE
        self.pipeline.state.value = "RUNNING"
        self.invoke(2)
        self.client.pipelines.stop_and_wait.assert_called_once()
        self.pipeline.state.value = "STOPPING"
        self.invoke(2)
        self.client.pipelines.wait_get_pipeline_idle.assert_called_once_with(
            pipeline_id="test-pipeline", timeout=WAIT_IDLE)


if __name__ == "__main__":
    unittest.main()
