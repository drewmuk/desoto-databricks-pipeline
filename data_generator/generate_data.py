
import csv
import random
import argparse
from pathlib import Path
from datetime import date, datetime, timedelta


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def generate_data(output_dir, run_date, seed=49):
    rng = random.Random(seed)
    output_dir = Path(output_dir) / run_date.isoformat()

    industries = [
        "Technology", "Healthcare", "Finance",
        "Retail", "Manufacturing", "Education"
    ]

    regions = ["West", "East", "Central", "South"]
    plans = {
        "Starter": 99,
        "Professional": 299,
        "Enterprise": 799
    }

    # 1. Customers
    customers = []

    for i in range(1, 201):
        customers.append({
            "customer_id": f"C{i:04d}",
            "company_name": f"Company {i}",
            "industry": rng.choice(industries),
            "region": rng.choice(regions),
            "signup_date": (
                run_date - timedelta(days=rng.randint(30, 1000))
            ).isoformat(),
            "employee_count": rng.choice(
                [10, 25, 50, 100, 250, 500, 1000]
            )
        })

    # 2. Subscriptions
    subscriptions = []

    for i in range(1, 251):
        customer = rng.choice(customers)
        plan = rng.choice(list(plans.keys()))

        subscriptions.append({
            "subscription_id": f"S{i:04d}",
            "customer_id": customer["customer_id"],
            "plan_name": plan,
            "monthly_price": plans[plan],
            "start_date": (
                run_date - timedelta(days=rng.randint(10, 700))
            ).isoformat(),
            "end_date": "",
            "status": rng.choices(
                ["active", "cancelled", "past_due"],
                weights=[85, 10, 5]
            )[0]
        })

    # 3. Usage events
    usage_events = []
    event_types = [
        "dashboard_view",
        "report_export",
        "api_call",
        "data_upload",
        "user_login"
    ]

    for i in range(1, 10001):
        subscription = rng.choice(subscriptions)

        event_time = datetime.combine(
            run_date,
            datetime.min.time()
        ) + timedelta(
            seconds=rng.randint(0, 86399)
        )

        usage_events.append({
            "event_id": f"E{i:07d}",
            "customer_id": subscription["customer_id"],
            "subscription_id": subscription["subscription_id"],
            "event_timestamp": event_time.isoformat(),
            "event_type": rng.choice(event_types),
            "quantity": rng.randint(1, 10)
        })

    # 4. Invoices
    invoices = []

    for i in range(1, 501):
        subscription = rng.choice(subscriptions)
        invoice_date = run_date - timedelta(
            days=rng.randint(0, 180)
        )

        invoices.append({
            "invoice_id": f"I{i:05d}",
            "customer_id": subscription["customer_id"],
            "subscription_id": subscription["subscription_id"],
            "invoice_date": invoice_date.isoformat(),
            "due_date": (
                invoice_date + timedelta(days=30)
            ).isoformat(),
            "amount": subscription["monthly_price"],
            "status": rng.choice(
                ["paid", "pending", "overdue"]
            )
        })

    # Write files
    datasets = {
        "customers": customers,
        "subscriptions": subscriptions,
        "usage_events": usage_events,
        "invoices": invoices
    }

    for name, rows in datasets.items():
        write_csv(output_dir / f"{name}.csv", rows)
        print(f"Generated {len(rows)} {name} records")

    print(f"\nOutput directory: {output_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--date",
        default=date.today().isoformat()
    )

    parser.add_argument(
        "--output",
        default="data"
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42
    )

    args = parser.parse_args()

    generate_data(
        Path(args.output),
        date.fromisoformat(args.date),
        args.seed
    )
