# Deploy the MySQL JDBC jobs

[databricks.yml](databricks.yml) defines two targets. Choose one workspace profile per target. Each deployment manages three jobs and uploads the local [notebook](ingest.py). First complete the [reader and schema setup](README.md) in each workspace. The bundle leaves every trigger paused by default.

| Target | Job key and target schema | UTC trigger | Job timeout |
| --- | --- | --- | --- |
| aws | `jdbc_serverless_hourly` | Minute 10 of each hour | 600 s |
| aws | `jdbc_serverless_daily` | 15:10 daily | 600 s |
| aws | `jdbc_serverless_fast2h` | 15:57 on the chosen date | 7,500 s |
| azure | `jdbc_classic_hourly` | Minute 10 of each hour | 960 s |
| azure | `jdbc_classic_daily` | 15:40 on December 16–18, 2026 | 960 s |
| azure | `jdbc_classic_fast2h` | 15:46 on Wednesday, December 16, 2026 | 8,100 s |

AWS uses standard-performance serverless jobs and an existing Unity Catalog JDBC connection. Azure starts a dedicated on-demand driver and two workers for each run, with Databricks Runtime 17.3 LTS and Connector/J 9.5.0. Use the same driver version in the AWS connection. The classic task reads the existing `benchmarklabs-mysql/mysql-reader` secret. Never pass a password as a bundle variable.

## Azure compute and timing

The hourly and daily jobs each use three [Standard_D2ads_v6](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/general-purpose/dadsv6-series) nodes with 2 vCPUs and 8 GiB each. The 15:40 daily trigger separates it from the 15:10 hourly run. The two-hour job uses three [Standard_E2ads_v6](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/memory-optimized/eadsv6-series) nodes with 2 vCPUs and 16 GiB each. Two overlapping clusters need 12 vCPUs, exceeding the pilot's 10-vCPU quota in the D family. The fast cluster draws on a separate family quota. Account for the different SKU and memory when comparing cost and timing.

Override `node_type` for hourly and daily runs or `fast_node_type` for the two-hour run. Each variable applies to both the driver and workers of its jobs. The 15:46 launch leaves 14 minutes for provisioning before the 16:00–18:00 UTC window. The fast job timeout covers 135 minutes, including warm-up.

## Validate each workspace

Use a current Databricks CLI with `bundle plan` support. Run PowerShell from `mysql/jdbc` in a clean checkout. Use separate shells for the two workspaces. Replace the sample profile names, catalog, connection or host and date with your own inputs. Keep the same values for validation, binding, planning and deploying.

```powershell
# For AWS
$target = 'aws'
$profile = 'lab-aws'
$env:BUNDLE_VAR_connection = 'mysql_jdbc'
```

```powershell
# For Azure
$target = 'azure'
$profile = 'lab-azure'
$env:BUNDLE_VAR_host = '<server>.mysql.database.azure.com'
```

```powershell
# For either target
$env:BUNDLE_VAR_target_catalog = 'lab'
$day = [datetime]::new(2030, 4, 12)
if ($target -eq 'azure') { $day = [datetime]::new(2026, 12, 16) }
$env:BUNDLE_VAR_fast_date_utc = $day.ToString('d M ? yyyy')
$env:BUNDLE_VAR_window_start_utc = $day.ToString("yyyy-MM-dd'T'16:00:00'Z'")
databricks current-user me -p $profile
databricks bundle validate --strict -p $profile -t $target
databricks bundle summary -p $profile -t $target
```

For a paired experiment, replace the example dates with the same future day on both targets. Update the Azure `daily_cron_utc` range independently if you move the experiment. The fast jobs launch before the shared 16:00–18:00 UTC window. To change it, set `fast_time_utc` to the launch second, minute and hour for each target, adjust `window_start_utc` and keep the warm-up under 15 minutes. Keep job timeouts long enough for warm-up and the full window. Adjust `hourly_cron_utc` and `daily_cron_utc` for other schedules. The configurable `pilot` label defaults to `mysql_261214`. Changing this tag reuses the same schemas. Use a fresh catalog to isolate a separate experiment.

## Adopt existing jobs before any deployment

1. Check the workspace, deployment identity and target. Keep the same deployer and bundle root across updates. A different deployment state can create duplicate jobs even when names match.
2. Compare the summary with the live job IDs, tags, run identity, notebook and destination schemas. Save the original job settings privately. If another bundle already manages a job, use its existing state. Do not bind a job twice.
3. For each existing unmanaged job, [bind its verified ID](https://docs.databricks.com/aws/en/dev-tools/cli/bundle-commands#databricks-bundle-deployment-bind) to the corresponding key from the table. Binding links deployment state to the job. The next deployment applies the configuration, including paused triggers, a workspace notebook and bundle-managed UI settings. Wait until a running benchmark finishes before applying changes.

```powershell
# One existing job at a time, in its own workspace
$key = Read-Host 'Job key from the table'
$jobId = Read-Host 'Verified existing job ID'
databricks jobs get $jobId -p $profile
databricks bundle deployment bind $key $jobId -p $profile -t $target
```

4. Review the plan for all three jobs. An existing job should be updated in place or unchanged. Stop if it shows an unexpected create, deletion or replacement. For a fresh workspace, expect three creates. Deploy only the reviewed plan.

```powershell
databricks bundle plan -p $profile -t $target
# After reviewing changes
databricks bundle deploy -p $profile -t $target
databricks bundle summary -p $profile -t $target
```

## Baseline and measurement

Use a one-off job parameter for a **new, empty** target. Skip existing baselines. Repeat for each new schema and check batch IDs against the writer.

```powershell
$key = Read-Host 'Job key for an empty target'
databricks bundle run -p $profile -t $target --params phase=baseline $key
```

All scheduled runs default to `phase=measured`. To enable a cadence, set its variable (`hourly_status`, `daily_status` or `fast2h_status`) to `UNPAUSED` and review the plan before deploying again. Keep explicit values for all three when changing only one schedule. Restore `PAUSED` for recurring schedules at the end of the experiment. Pausing a trigger does not stop a run in progress.

The jobs disable queuing and retries and allow one active run each. For serverless attribution, verify the workspace usage policy and reconcile billing by workspace, job and run ID. Job tags and Azure cluster tags carry the project, pilot, method, cadence and compute type.
