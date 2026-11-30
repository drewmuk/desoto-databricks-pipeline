import csv
import random
import argparse
from pathlib import Path
from datetime import date, datetime, timedelta

# Non-key columns that can be blanked out by null_rate.
# IDs and foreign keys are left intact so joins still work.
NULLABLE_COLUMNS = {
    "customers": ["industry", "region", "employee_count"],
    "subscriptions": ["plan_name", "monthly_price", "status"],
    "usage_events": ["event_type", "quantity"],
    "invoices": ["amount", "due_date", "status"],
}

# Datasets that receive exact duplicate rows via duplicate_records.
DUPLICATE_DATASETS = {"usage_events", "invoices"}

# Datasets that stay identical across drops (same rows, same nulls).
DIMENSION_DATASETS = {"customers", "subscriptions"}

# Late-arriving usage events are dated 1 to MAX_LATE_DAYS days before the drop date.
MAX_LATE_DAYS = 7

# Fixed date that dimension dates (signup_date, start_date) count back from,
# so customers and subscriptions are identical in every drop.
# Keep it on or before your earliest run date.
DIMENSION_ANCHOR_DATE = date(2026, 11, 1)

INDUSTRIES = ["Technology", "Healthcare", "Finance", "Retail", "Manufacturing", "Education"]
REGIONS = ["West", "East", "Central", "South"]
PLANS = {"Starter": 99, "Professional": 299, "Enterprise": 799}
PLAN_NAMES = list(PLANS)
EMPLOYEE_COUNTS = [10, 25, 50, 100, 250, 500, 1000]
SUB_STATUSES = ["active", "cancelled", "past_due"]
SUB_STATUS_WEIGHTS = [85, 10, 5]
EVENT_TYPES = ["dashboard_view", "report_export", "api_call", "data_upload", "user_login"]
INVOICE_STATUSES = ["paid", "pending", "overdue"]


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def inject_nulls(rows, columns, rate, rng):
    """Blank each listed cell with probability `rate` (0-1)."""
    if rate == 0:
        return
    rand = rng.random
    for row in rows:
        for col in columns:
            if rand() < rate:
                row[col] = ""


def inject_duplicates(rows, rate, rng):
    """Append exact copies of a random sample of rows, then shuffle."""
    n = int(len(rows) * rate)
    if n == 0:
        return rows
    rows = rows + [dict(r) for r in rng.sample(rows, n)]
    rng.shuffle(rows)
    return rows


def generate_data(
    output_dir,
    run_date,
    seed=42,
    duplicate_records=0.0,
    null_rate=0.0,
    late_arrival_rate=0.0,
):
    """Write one day's drop of CSV files.

    duplicate_records, null_rate and late_arrival_rate are decimals (0-1),
    e.g. 0.03 means 3%.

    Layout: <output_dir>/<table>/<table>_<run_date>.csv
    """
    for name, value in [
        ("duplicate_records", duplicate_records),
        ("null_rate", null_rate),
        ("late_arrival_rate", late_arrival_rate),
    ]:
        if not 0 <= value <= 1:
            raise ValueError(f"{name} must be between 0 and 1")

    rng = random.Random(seed)
    # Separate stream, so DQ settings never change the base data
    dq_rng = random.Random(f"dq-{seed}-{run_date}")
    # Dimension nulls use a date-independent stream, so they repeat every drop
    dim_dq_rng = random.Random(f"dq-dim-{seed}")
    output_dir = Path(output_dir)

    # 1. Customers
    customers = [
        {
            "customer_id": f"C{i:04d}",
            "company_name": f"Company {i}",
            "industry": rng.choice(INDUSTRIES),
            "region": rng.choice(REGIONS),
            "signup_date": (DIMENSION_ANCHOR_DATE - timedelta(days=rng.randint(30, 1000))).isoformat(),
            "employee_count": rng.choice(EMPLOYEE_COUNTS),
        }
        for i in range(1, 201)
    ]

    # 2. Subscriptions
    subscriptions = []
    for i in range(1, 251):
        customer = rng.choice(customers)
        plan = rng.choice(PLAN_NAMES)
        subscriptions.append({
            "subscription_id": f"S{i:04d}",
            "customer_id": customer["customer_id"],
            "plan_name": plan,
            "monthly_price": PLANS[plan],
            "start_date": (DIMENSION_ANCHOR_DATE - timedelta(days=rng.randint(10, 700))).isoformat(),
            "end_date": "",
            "status": rng.choices(SUB_STATUSES, weights=SUB_STATUS_WEIGHTS)[0],
        })

    # Dimensions above keep the base seed, so they are stable across days.
    # Facts below use a per-day seed, so IDs and rows differ from drop to drop.
    rng = random.Random(seed + run_date.toordinal())
    choice, randint = rng.choice, rng.randint
    day_start = datetime.combine(run_date, datetime.min.time())
    date_tag = f"{run_date:%Y%m%d}"

    # 3. Usage events
    usage_events = []
    for i in range(1, 10001):
        subscription = choice(subscriptions)
        event_time = day_start + timedelta(seconds=randint(0, 86399))

        # Late arrival: the row is in today's drop but happened days earlier
        if dq_rng.random() < late_arrival_rate:
            event_time -= timedelta(days=dq_rng.randint(1, MAX_LATE_DAYS))

        usage_events.append({
            "event_id": f"E{date_tag}-{i:05d}",
            "customer_id": subscription["customer_id"],
            "subscription_id": subscription["subscription_id"],
            "event_timestamp": event_time.isoformat(),
            "event_type": choice(EVENT_TYPES),
            "quantity": randint(1, 10),
        })

    # 4. Invoices
    invoices = []
    for i in range(1, 501):
        subscription = choice(subscriptions)
        invoice_date = run_date - timedelta(days=randint(0, 180))
        invoices.append({
            "invoice_id": f"I{date_tag}-{i:04d}",
            "customer_id": subscription["customer_id"],
            "subscription_id": subscription["subscription_id"],
            "invoice_date": invoice_date.isoformat(),
            "due_date": (invoice_date + timedelta(days=30)).isoformat(),
            "amount": subscription["monthly_price"],
            "status": choice(INVOICE_STATUSES),
        })

    # Write files
    datasets = {
        "customers": customers,
        "subscriptions": subscriptions,
        "usage_events": usage_events,
        "invoices": invoices,
    }

    for name, rows in datasets.items():
        # Nulls first, so duplicates are exact copies of the nulled rows
        null_rng = dim_dq_rng if name in DIMENSION_DATASETS else dq_rng
        inject_nulls(rows, NULLABLE_COLUMNS[name], null_rate, null_rng)
        if name in DUPLICATE_DATASETS:
            rows = inject_duplicates(rows, duplicate_records, dq_rng)
        write_csv(output_dir / name / f"{name}_{run_date.isoformat()}.csv", rows)
        print(f"Generated {len(rows)} {name} records")

    print(f"\nOutput directory: {output_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--output", type=Path, default=Path("data"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--duplicate-records", type=float, default=0.0,
        help="fraction of usage_events/invoices rows duplicated, 0-1 (0.03 = 3%%)",
    )
    parser.add_argument(
        "--null-rate", type=float, default=0.0,
        help="chance each nullable cell is blank, 0-1 (0.05 = 5%%)",
    )
    parser.add_argument(
        "--late-arrival-rate", type=float, default=0.0,
        help="fraction of usage events dated 1-7 days before the drop date, 0-1 (0.1 = 10%%)",
    )
    args = parser.parse_args()

    generate_data(
        args.output,
        args.date,
        args.seed,
        args.duplicate_records,
        args.null_rate,
        args.late_arrival_rate,
    )