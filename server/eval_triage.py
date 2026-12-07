import os
import csv
import sys
from pathlib import Path

from app.triage import triage_complaint


def evaluate(seed_dir="seed_data"):
    csv_path = Path(seed_dir) / "complaints.csv"

    with open(csv_path, "r", newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    category_correct = 0
    priority_correct = 0
    both_correct = 0

    wrong_category_ids = []
    priority_mismatches = []

    for row in rows:
        result = triage_complaint(row["text"])

        true_category = row["true_category"]
        true_priority = row["true_priority"]

        category_match = result["category"] == true_category
        priority_match = result["priority"] == true_priority

        if category_match:
            category_correct += 1
        else:
            wrong_category_ids.append(row["id"])

        if priority_match:
            priority_correct += 1
        else:
            priority_mismatches.append({
                "id": row["id"],
                "true": true_priority,
                "predicted": result["priority"]
            })

        if category_match and priority_match:
            both_correct += 1

    total = len(rows)

    print("\n===== COMPLAINT TRIAGE EVALUATION =====")
    print(f"Total complaints: {total}")
    print(
        f"Category accuracy: {category_correct}/{total} "
        f"({category_correct / total * 100:.2f}%)"
    )
    print(
        f"Priority accuracy: {priority_correct}/{total} "
        f"({priority_correct / total * 100:.2f}%)"
    )
    print(
        f"Both correct: {both_correct}/{total} "
        f"({both_correct / total * 100:.2f}%)"
    )

    print("\nWrong category IDs:")
    print(wrong_category_ids)

    print("\nPriority mismatches:")
    for item in priority_mismatches:
        print(item)


if __name__ == "__main__":
    # Enable the extra rule only when --with-rule is provided.
    if "--with-rule" in sys.argv:
        os.environ["TRIAGE_EXTRA_RULE"] = "1"
    else:
        os.environ.pop("TRIAGE_EXTRA_RULE", None)

    # Allow an optional seed directory argument.
    directory = next(
        (
            arg for arg in sys.argv[1:]
            if not arg.startswith("--")
        ),
        "seed_data"
    )

    evaluate(directory)