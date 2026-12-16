"""MySQL benchmark simulations, in USD before credits. No network or cloud jobs.

Run python cost_model.py for the article, --curves to reconcile Fivetran fees,
or --snowpark to vary billed time. All output is CSV. Each scenario stands alone.
Default SQL idle is one minute via the API. Use --idle-minutes 5 for the prior case.
A normalized month is 30 days. Annual figures assume twelve equal volumes.
Amounts are rounded for display only. Python 3.9+ with no external packages.
"""
import argparse
import csv
import sys
from decimal import Decimal as D, ROUND_HALF_UP

# Hourly and daily inputs, respectively. All unit prices are model inputs.
HOURS, MONTH_HOURS, IDS_PER_HOUR = 72, 720, 10_000
RUNS = (("Hourly", 1), ("Daily", 24))
DBU = D("0.35")
QUERY_DBU = (D("0.25"), D("0.50"))
# Scheduled MySQL CDC, separate from the two-hour continuous example.
# Extraction has a 10-minute minimum. Apply time and DBUs/h are assumptions.
CDC_DBU_H = D("12")
CDC_EXTRACT_MIN, CDC_APPLY_MIN = 10, 2
SERVERLESS_DBU = (D("1"), D("1.5"))
NODES, DBU_PER_NODE_H, JOB_DBU, VM_H = 3, D("0.50"), D("0.30"), D("0.12")
CLASSIC_MIN = (7, 10)
CREDIT = D("2")
XS_CREDITS_H = {"Gen1": D("1"), "Gen2": D("1.25")}  # Azure East US
POOL_NODES, POOL_CREDITS_H = 2, D("0.11")
XS_MIN = (2, 4)  # includes resume minimum and idle time
# Serverless warehouse API auto_stop_mins=1, modeled once per separate wake.
SQL_H = 4 * D("0.70")
SQL_WORK_SECONDS, SQL_IDLE_MINUTES = (36, 120), 1

# Quoted connector fees for one chargeable connection, excluding destination SQL.
QUOTES = {
    "Standard": {720_000: D("361.39"), 7_200_000: D("1195.59")},
    "Enterprise": {20_000: D("18.23"), 720_000: D("481.39"), 7_200_000: D("1594.13")},
}
DISCOUNT, MIN_ANNUAL = D("0.05"), D("12000")
FIRST_BAND_MAX = {"Standard": 37_900, "Enterprise": 50_526}

# Fivetran Service Consumption Table v11, effective 2026-11-01.
# https://www.fivetran.com/legal/service-consumption-table
# Connection MAR thresholds in rows, with (base fee, incremental price per 1M).
BANDS = {
    "Standard": [(1, "5", "495"), (1_000_000, "500", "170"), (4_000_000, "1010", "58")],
    "Enterprise": [(1, "5", "661.67"), (1_000_000, "666.67", "226.67"),
                   (4_000_000, "1346.67", "77.33")],
}


def table_fee(plan, mar):
    """Use printed coefficients independently of the estimator quotes."""
    if not 0 <= mar < 16_000_000:
        raise ValueError("Only the first three paid MAR bands are modeled")
    if mar == 0:
        return D(0)
    threshold, base, rate = max(tier for tier in BANDS[plan] if tier[0] <= mar)
    return D(base) + D(rate) * (mar - threshold) / 1_000_000


def commitment(plan, monthly_fee):
    """Annual service spend in the first discount band, or None outside it.

    https://fivetran.com/docs/core-concepts/usage-based-pricing/billing-and-plans
    """
    annual_list = monthly_fee * 12
    net = annual_list * (1 - DISCOUNT)
    if net >= MIN_ANNUAL and annual_list <= FIRST_BAND_MAX[plan]:
        return net
    return None


def warehouse(generation, minutes, runs):
    return CREDIT * XS_CREDITS_H[generation] * minutes * runs / 60


def costs(hours, idle_minutes=SQL_IDLE_MINUTES):
    """Map (method, cadence) to (service, compute) for the selected period."""
    rows = {}
    for i, (cadence, interval) in enumerate(RUNS):
        runs = hours // interval
        node_hours = D(NODES * CLASSIC_MIN[i] * runs) / 60
        xs = warehouse("Gen1", XS_MIN[i], runs)
        sql = SQL_H * (SQL_WORK_SECONDS[i] + 60 * idle_minutes) * runs / 3600
        rows["Lakeflow query", cadence] = D(0), DBU * QUERY_DBU[i] * runs
        cdc_dbu = CDC_DBU_H * (CDC_EXTRACT_MIN + CDC_APPLY_MIN) * runs / 60
        rows["Lakeflow CDC", cadence] = D(0), DBU * cdc_dbu
        rows["JDBC serverless", cadence] = D(0), DBU * SERVERLESS_DBU[i] * runs
        rows["JDBC classic", cadence] = node_hours * DBU_PER_NODE_H * JOB_DBU, node_hours * VM_H
        rows["Snowflake Openflow", cadence] = POOL_NODES * POOL_CREDITS_H * CREDIT * hours, xs
        rows["Snowpark JDBC", cadence] = D(0), xs
        for plan, fees in QUOTES.items():
            rows["Fivetran " + plan, cadence] = fees[hours * IDS_PER_HOUR], sql
    return rows


def scenarios(idle_minutes=SQL_IDLE_MINUTES):
    yield ("method", "sync", "service_72h", "compute_72h", "total_72h", "per_1m_72h",
           "service_30d", "compute_30d", "total_30d", "commit_service_30d",
           "commit_total_30d", "commit_service_12x", "commit_total_12x")
    short, month = costs(HOURS, idle_minutes), costs(MONTH_HOURS, idle_minutes)
    millions = D(HOURS * IDS_PER_HOUR) / 1_000_000
    for method in dict.fromkeys(name for name, _ in short):
        for cadence, _ in RUNS:
            fee, compute = short[method, cadence]
            service, sql = month[method, cadence]
            plan = method.removeprefix("Fivetran ")
            annual = commitment(plan, service) if plan in QUOTES else None
            extra = ("",) * 4 if annual is None else (
                annual / 12, annual / 12 + sql, annual, annual + sql * 12)
            yield (method, cadence, fee, compute, fee + compute, (fee + compute) / millions,
                   service, sql, service + sql, *extra)


def curves():
    yield ("plan", "mar", "table_fee", "quoted_fee", "quote_minus_table",
           "quoted_fee_if_already_committed_5pct", "standalone_12x_commit_service")
    for plan, fees in QUOTES.items():
        for mar in sorted({20_000, *fees}):
            table = table_fee(plan, mar).quantize(D("0.01"), ROUND_HALF_UP)
            if mar in fees:
                quote = fees[mar]
                yield (plan, mar, table, quote, quote - table, quote * (1 - DISCOUNT),
                       commitment(plan, quote) or "")
            else:
                yield (plan, mar, table, "", "", "", "")


def snowpark():
    yield ("azure_xs", "billed_min_per_run", "usd_per_run", "hourly_72h",
           "daily_72h", "hourly_30d", "daily_30d")
    runs = HOURS, HOURS // 24, MONTH_HOURS, MONTH_HOURS // 24
    for generation in XS_CREDITS_H:
        for minutes in (1, 2, 4, 5, 10, 15, 30, 60):
            single = warehouse(generation, minutes, 1).quantize(D("0.0001"), ROUND_HALF_UP)
            totals = (warehouse(generation, minutes, n) for n in runs)
            yield (generation, minutes, str(single), *totals)


def formatted(rows):
    for row in rows:
        yield [format(v.quantize(D("0.01"), ROUND_HALF_UP), "f") if isinstance(v, D) else str(v)
               for v in row]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--curves", action="store_true", help="compare Fivetran quotes to v11")
    mode.add_argument("--snowpark", action="store_true", help="vary warehouse time and generation")
    parser.add_argument("--idle-minutes", type=int, default=SQL_IDLE_MINUTES,
                        help="assumed idle minutes per Fivetran SQL wake (default 1)")
    args = parser.parse_args()
    if not 1 <= args.idle_minutes <= 58:
        parser.error("use 1 to 58 idle minutes so hourly warehouse sessions remain separate")
    output = curves() if args.curves else snowpark() if args.snowpark else scenarios(args.idle_minutes)
    csv.writer(sys.stdout, lineterminator="\n").writerows(formatted(output))
