# Two-hour integrated MySQL CDC window

This standalone bundle schedules two short serverless notebook jobs for **one existing continuous pipeline**. Both jobs start paused. There is no pipeline resource, connection, credential or two-hour waiting task in this bundle. The parent query bundle and its manual CDC example remain independent.

## Before deployment

- Use an idle, dedicated integrated MySQL CDC pipeline with `continuous=true` and no other scheduler. Its connection, certificate verification, replication access and staging storage must already work.
- Set pipeline tags `project=benchmarklabs`, `method=lakeflow_cdc`, `cadence=continuous2h` and `pilot=<unique-pilot>`. Use a new pilot for each window. Keep this identity unchanged until the backup stop finishes. Never share this pipeline with another workload during the window.
- Use a run identity that can read both job definitions, read the pipeline, and start and stop its updates. Limit job editing and run permissions to trusted operators. The notebook uses the Databricks SDK for Python and native notebook authentication. No package installation is performed.
- Check serverless notebook availability and capacity for two concurrent stop runs. Use an authenticated Databricks CLI profile and CLI 1.27.0 or later.

## Configure a single UTC window

From this directory, choose a future whole UTC minute with enough time for deployment. Supply the actual pipeline ID and pilot locally. The date below is an example.

```bash
export DATABRICKS_CONFIG_PROFILE='<profile>'
export BUNDLE_VAR_pipeline_id='<existing-pipeline-id>'
export BUNDLE_VAR_pilot='<unique-pilot>'
python -B -c "from controller import show_window; show_window('2026-12-16T16:00:00Z')"
```

Copy the three printed exports into the same shell. For this example they are

```bash
export BUNDLE_VAR_start_utc='2026-12-16T16:00:00Z'
export BUNDLE_VAR_start_cron='0 58 15 16 12 ? 2026'
export BUNDLE_VAR_stop_cron='0 0,5 18 16 12 ? 2026'
```

## Arm the stops first

1. Deploy both jobs paused. Review the plan before deploying.

   ```bash
   export BUNDLE_VAR_start_pause=PAUSED
   export BUNDLE_VAR_stop_pause=PAUSED
   databricks bundle validate -t window --strict
   databricks bundle plan -t window
   databricks bundle deploy -t window
   ```

2. Enable the stop job only. Confirm its date, UTC timezone, both trigger times, pipeline ID and pilot in Jobs & Pipelines. Leave it enabled through the backup run.

   ```bash
   export BUNDLE_VAR_stop_pause=UNPAUSED
   databricks bundle deploy -t window
   ```

3. In the same shell, enable the start job. Confirm both schedules are active before the first trigger.

   ```bash
   export BUNDLE_VAR_start_pause=UNPAUSED
   databricks bundle deploy -t window
   ```

The start controller launches two minutes early and can wait up to five minutes. It checks the deployed start and stop definitions, including the two stop triggers. It requests an update only while the pipeline is idle and the clock is in the first five minutes of the window. Both actions verify the returned ID, all four pipeline tags and continuous mode.

The stop job runs at the requested start plus two hours and again five minutes later. If the cutoff minute is 55 through 59, the backup runs 45 seconds later within the same minute. The second run may overlap the first. Each run can wait up to five minutes before cutoff and up to two minutes for an idle pipeline. A delayed stop remains valid for the pinned pilot. A stop that finds the pipeline idle does nothing.

**Monitor the cutoff.** Scheduling delays, service failures, permission changes or altered tags can prevent timely shutdown. The timeout of a controller job does not terminate the pipeline. If necessary, stop the dedicated pipeline directly in Jobs & Pipelines and verify `IDLE`. After the backup run, confirm the pipeline is idle, set both pause variables back to `PAUSED` and redeploy. Include controller jobs in the measured compute cost.

## Offline checks

Run `python -B -m unittest -v test_controller` from this directory. The tests use a simulated clock and SDK responses with no workspace access.
