"""Convert an anonymized cost.sql extract into managed compute sensitivities.

python calibrate.py usage.csv [--samples samples.csv] > comparison.csv
Add --hourly for the paired December 16 snapshot using cost_model.py quotes.

Use one snapshot. Do not concatenate overlapping extracts. The optional samples
file maps each (workspace_id, resource_id, cadence) to a method and the number
of successful scheduled runs supported by independent evidence across ALL
clean timed rows. Run counts do not prove unique rows or batches. Never infer
them from meter rows, elapsed hours or scheduled triggers. Leave verified_runs
blank if run or billing coverage is incomplete. In the 2026-12-16 sample the
23 Lakeflow runs have successful run history. The 22 Fivetran runs each have
a 10,000-row INSERT/MERGE and a paired warehouse interval. The mixed metadata
hour is excluded for SQL only. First and last timestamps can span such gaps.
free_rate_usd is a hypothetical rate for timed Lakeflow free DBUs only.
Optional warehouse_seconds is total measured SQL uptime for the same timed
sample. It is a cross-check only. Metered SQL already includes idle time.

All projections are for compute at the observed activity mix. They exclude
Fivetran MAR, credits and invoices. No access to cloud resources is required.
"""
import argparse
import csv
import sys
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal as D, InvalidOperation, ROUND_HALF_UP

KEY = ("workspace_id", "resource_id", "cadence")
USAGE = (*KEY, "phase", "sku_name", "rate_usd", "net_dbu", "list_usd",
         "rows_n", "retractions", "restatements", "first_utc", "last_utc")
SAMPLES = (*KEY, "method", "verified_runs", "free_rate_usd")
PHASES = {"setup", "mixed", "timed", "fast", "pilot", "partial"}
METHODS = {"lakeflow_query", "lakeflow_cdc", "fivetran_sql"}
FREE = "LAKEFLOW_CONNECT_FREE_USAGE"
RUNS = {"hourly": (72, 720), "daily": (3, 30)}
OTHER = {"source": "writer", "cdc_start": "cdc_controller", "cdc_stop": "cdc_controller",
         "tls": "lakeflow_cdc", "continuous2h": "lakeflow_cdc"}
CADENCES = {*RUNS, *OTHER, "fast", "fast2h", "pilot", "continuous", "setup"}


def num(value):
    """Blank means unknown. Keep signed corrections."""
    value = value.strip().replace("\u2212", "-")
    if value.lower() in {"", "null", "-", "\u2013", "\u2014"}:
        return None
    v = D(value)
    if not v.is_finite():
        raise ValueError("Non-finite number")
    return v


def utc(value):
    stamp = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def iso(value):
    return value.isoformat().replace("+00:00", "Z")


def records(stream, required):
    reader = csv.DictReader(stream)
    if not reader.fieldnames or set(required) - set(reader.fieldnames):
        raise ValueError("Required headers: " + ",".join(required))
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"CSV field count at line {reader.line_num}")
        key = tuple(row[k].strip() for k in KEY)
        key = (*key[:2], key[2].lower())
        if not all(key) or key[2] not in CADENCES:
            raise ValueError("Use a nonempty resource key and a recognized cadence")
        yield key, row


def calibrate(usage, samples=None):
    mappings, groups, labels = {}, defaultdict(list), {}
    if samples is not None:
        for key, row in records(samples, SAMPLES):
            method = row["method"].strip().lower()
            count = int(row["verified_runs"].strip() or 0)
            rate = num(row["free_rate_usd"])
            seconds = num(row.get("warehouse_seconds", ""))
            if key in mappings or method not in METHODS or count < 0:
                raise ValueError("Duplicate or invalid sample mapping")
            if rate is not None and (method == "fivetran_sql" or rate <= 0):
                raise ValueError("Free SKU sensitivity requires a positive Lakeflow rate")
            if seconds is not None and (method != "fivetran_sql" or seconds < 0):
                raise ValueError("Warehouse seconds apply to Fivetran SQL only")
            mappings[key] = method, count, rate, seconds

    seen = set()
    for key, row in records(usage, USAGE):
        phase = row["phase"].strip().lower()
        sku = row["sku_name"].strip().upper()
        first, last = utc(row["first_utc"]), utc(row["last_utc"])
        rate = num(row["rate_usd"])
        identity = key, sku, rate, first, last
        if identity in seen or phase not in PHASES or not sku or first >= last:
            raise ValueError("Duplicate aggregate, invalid phase, SKU or UTC range")
        seen.add(identity)
        dbu, amount = num(row["net_dbu"]), num(row["list_usd"])
        n, retract, restate = (int(row[k]) for k in ("rows_n", "retractions", "restatements"))
        if dbu is None or min(retract, restate) < 0 or n < 1 or retract + restate > n:
            raise ValueError("Invalid signed DBUs or meter record counts")
        if sku == FREE:
            if amount or rate:
                raise ValueError("Do not price free usage in the ledger. Use free_rate_usd")
            amount = D(0)
        elif rate is None or amount is None:
            amount = None
        elif rate < 0 or abs(amount - dbu * rate) > D("0.00001"):
            raise ValueError("Inconsistent rate and list total. Use unrounded meter values")
        labels.setdefault(key, f"meter_{len(labels) + 1}")
        groups[key, phase].append((sku, dbu, amount, n, retract, restate, first, last))

    if not groups:
        raise ValueError("Empty usage extract means unknown spend")
    for (key, phase), rows in groups.items():
        default = OTHER.get(key[2], "unmapped")
        method, count, rate, seconds = mappings.get(key, (default, 0, None, None))
        sku, dbu, amount, n, retract, restate, first, last = zip(*rows)
        free = sum((q for s, q in zip(sku, dbu) if s == FREE), D(0))
        net = sum(dbu)
        listed = None if None in amount else sum(amount)
        timed = phase == "timed" and key[2] in RUNS
        equiv = None
        if timed and listed is not None and (not free or rate is not None):
            equiv = listed + free * (rate or 0)
        per_run = short = month = None
        if listed is None:
            status = "missing_price"
        elif not timed:
            status = "observed_only"
        elif not count:
            status = "unverified_run_count"
        elif equiv is None:
            status = "free_rate_unspecified"
        elif net <= 0 or net < free or free < 0 or equiv <= 0:
            status = "review_corrections"
        else:
            status = "single_run" if count == 1 else "projected"
            per_run = equiv / count
            short, month = (per_run * runs for runs in RUNS[key[2]])
        yield dict(resource=labels[key], method=method, cadence=key[2], phase=phase,
                   first_utc=iso(min(first)), last_utc=iso(max(last)), rows_n=sum(n),
                   retractions=sum(retract), restatements=sum(restate),
                   net_dbu=net, free_dbu=free, metered_list_usd=listed,
                   free_rate_usd=rate if timed and free else None, paid_equiv_usd=equiv,
                   sql_2xs_equiv_hours=net / 4 if method == "fivetran_sql" else None,
                   warehouse_seconds=seconds if timed else None,
                   verified_runs=count if timed and count else None, status=status,
                   paid_usd_per_run=per_run, paid_compute_72h_usd=short,
                   paid_compute_30d_usd=month)


def hourly_snapshot(rows):
    """16 December only. Reconcile the hourly split before combining service and compute."""
    import cost_model as model

    rows = list(rows)
    by_method = {r["method"]: r for r in rows
                 if r["cadence"] == "hourly" and r["phase"] == "timed"}
    lf, sql = by_method.get("lakeflow_query"), by_method.get("fivetran_sql")
    from pathlib import Path
    with Path(__file__).with_name("hourly-split-2026-12-16.csv").open(encoding="utf-8") as f:
        parts = list(csv.DictReader(f))
    clean = [r for r in parts if r["include_in_match"] == "yes"]
    mixed = [r for r in parts if r["include_in_match"] == "no"]
    matched = sum(int(r["hours"]) for r in clean)
    total = sum(int(r["hours"]) for r in parts)
    lf_clean = sum(D(r["lakeflow_dbu"]) for r in clean)
    sql_clean = sum(D(r["sql_dbu"]) for r in clean)
    sql_mixed = sum(r["net_dbu"] for r in rows if r["cadence"] == "hourly"
                    and r["method"] == "fivetran_sql" and r["phase"] == "mixed")
    if (not lf or not sql or not clean or not mixed or len(parts) != len(clean) + len(mixed)
            or lf["verified_runs"] != total or sql["verified_runs"] != matched
            or lf["free_dbu"] != lf["net_dbu"] or lf["free_rate_usd"] != model.DBU
            or lf["net_dbu"] != sum(D(r["lakeflow_dbu"]) for r in parts)
            or sql["net_dbu"] != sql_clean or sql["paid_usd_per_run"] is None
            or sql_mixed != sum(D(r["sql_dbu"]) for r in mixed)):
        raise ValueError("The hourly split must reconcile to the meter totals and verified runs")

    yield ("method", "sample", "verified_runs", "service_72h", "compute_72h",
           "total_72h", "per_1m_72h", "service_30d", "compute_30d", "total_30d",
           "commit_service_30d", "commit_total_30d")
    # Replace baseline compute. Never add idle, MAR or DBUs a second time.
    millions = D(model.HOURS * model.IDS_PER_HOUR) / 1_000_000
    for plan in (None, *model.QUOTES):
        if plan is None:
            method = "Lakeflow query"
            fee = service = D(0)
            annual = None
            per_run = lf_clean * lf["free_rate_usd"] / matched
        else:
            method = "Fivetran " + plan
            fee = model.QUOTES[plan][model.HOURS * model.IDS_PER_HOUR]
            service = model.QUOTES[plan][model.MONTH_HOURS * model.IDS_PER_HOUR]
            annual = model.commitment(plan, service)
            per_run = sql["paid_usd_per_run"]
        short, month = per_run * model.HOURS, per_run * model.MONTH_HOURS
        committed = ("", "") if annual is None else (annual / 12, annual / 12 + month)
        yield (method, "matched", matched, fee, short, fee + short, (fee + short) / millions,
               service, month, service + month, *committed)

    # Sensitivity only, includes the hour that cannot be isolated for SQL.
    short, month = lf["paid_compute_72h_usd"], lf["paid_compute_30d_usd"]
    yield ("Lakeflow query", "full", total, D(0), short, short, short / millions,
           D(0), month, month, "", "")


def output(rows, target):
    writer = None
    for row in rows:
        if writer is None:
            writer = csv.DictWriter(target, fieldnames=list(row), lineterminator="\n")
            writer.writeheader()
        for k, v in row.items():
            if isinstance(v, D):
                row[k] = format(v.quantize(D("0.00000001"), ROUND_HALF_UP), "f")
        writer.writerow(row)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("usage", type=argparse.FileType("r", encoding="utf-8-sig"))
    parser.add_argument("--samples", type=argparse.FileType("r", encoding="utf-8-sig"))
    parser.add_argument("--hourly", action="store_true", help="compare 2026-12-16 hourly cases")
    args = parser.parse_args()
    try:
        rows = calibrate(args.usage, args.samples)
        if args.hourly:
            from cost_model import formatted
            csv.writer(sys.stdout, lineterminator="\n").writerows(formatted(hourly_snapshot(rows)))
        else:
            output(rows, sys.stdout)
    except (ValueError, InvalidOperation) as exc:
        parser.error(str(exc))
