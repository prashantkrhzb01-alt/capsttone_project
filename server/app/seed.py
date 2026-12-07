
import csv
import json
import sys
from pathlib import Path
from datetime import date

from passlib.context import CryptContext

from .database import Base, engine, SessionLocal
from . import models

# Password hashing configuration
pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)

DEMO_PASSWORD = "Amul@2606"


def read_csv(seed_dir, filename):
    """Read a CSV file and return its rows as dictionaries."""
    file_path = Path(seed_dir) / filename

    with open(file_path, "r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def load(seed_dir):
    """Drop existing tables and load all six CSV files."""

    # Remove old tables and recreate them
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        # Hash the shared demo password only once
        password_hash = pwd_context.hash(DEMO_PASSWORD)

        # 1. Load parlours
        rows = read_csv(seed_dir, "parlours.csv")

        db.add_all([
            models.Parlour(
                id=int(row["id"]),
                name=row["name"],
                city=row["city"]
            )
            for row in rows
        ])
        db.flush()

        # 2. Load users
        rows = read_csv(seed_dir, "users.csv")

        db.add_all([
            models.User(
                id=int(row["id"]),
                full_name=row["full_name"],
                email=row["email"].lower(),
                role=row["role"],
                parlour_id=(
                    int(row["parlour_id"])
                    if row["parlour_id"].strip()
                    else None
                ),
                hashed_password=password_hash
            )
            for row in rows
        ])
        db.flush()

        # 3. Load products
        rows = read_csv(seed_dir, "products.csv")

        db.add_all([
            models.Product(
                id=int(row["id"]),
                parlour_id=int(row["parlour_id"]),
                name=row["name"],
                category=row["category"],
                price_inr=int(row["price_inr"]),
                stock=int(row["stock"])
            )
            for row in rows
        ])
        db.flush()

        # 4. Load orders
        rows = read_csv(seed_dir, "orders.csv")

        db.add_all([
            models.Order(
                id=int(row["id"]),
                customer_id=int(row["customer_id"]),
                parlour_id=int(row["parlour_id"]),
                pickup_slot=row["pickup_slot"],
                status=row["status"],
                placed_on=date.fromisoformat(row["placed_on"]),
                total_inr=int(row["total_inr"])
            )
            for row in rows
        ])
        db.flush()

        # 5. Load order items
        rows = read_csv(seed_dir, "order_items.csv")

        db.add_all([
            models.OrderItem(
                order_id=int(row["order_id"]),
                product_id=int(row["product_id"]),
                quantity=int(row["quantity"]),
                unit_price_inr=int(row["unit_price_inr"])
            )
            for row in rows
        ])
        db.flush()

        
        # 6. Load complaints using offline AI triage
        from .triage import triage_complaint
        import mock_desk_ai

        rows = read_csv(seed_dir, "complaints.csv")

        complaints = []

        for row in rows:
            complaint_text = row["text"]

            # Run the same triage pipeline used by POST /complaints.
            triage_result = triage_complaint(complaint_text)

            # Generate the complaint embedding.
            embedding = mock_desk_ai.mock_embed(
                complaint_text
            )

            complaints.append(
                models.Complaint(
                    id=int(row["id"]),
                    customer_id=int(row["customer_id"]),
                    parlour_id=int(row["parlour_id"]),
                    text=complaint_text,
                    true_category=row["true_category"],
                    true_priority=row["true_priority"],
                    created_on=date.fromisoformat(row["created_on"]),
                    category=triage_result["category"],
                    priority=triage_result["priority"],
                    sentiment=triage_result["sentiment"],
                    summary=triage_result["summary"],
                    needs_review=triage_result["needs_review"],
                    embedding=json.dumps(embedding)
                )
            )

        db.add_all(complaints)
        db.flush()


        # Save all records
        db.commit()

        # Print the number of records in each table
        print("\nDatabase seed completed successfully!")

        tables = [
            ("parlours", models.Parlour),
            ("users", models.User),
            ("products", models.Product),
            ("orders", models.Order),
            ("order_items", models.OrderItem),
            ("complaints", models.Complaint)
        ]

        for table_name, model in tables:
            count = db.query(model).count()
            print(f"{table_name}: {count}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    directory = sys.argv[1] if len(sys.argv) > 1 else "seed_data"
    load(directory)
