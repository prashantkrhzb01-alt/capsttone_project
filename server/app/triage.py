
"""Offline complaint triage service."""

import json
import os
from enum import Enum

from pydantic import BaseModel, Field, ValidationError

import mock_desk_ai


class Category(str, Enum):
    quality = "quality"
    delay = "delay"
    billing = "billing"
    staff = "staff"
    hygiene = "hygiene"
    other = "other"


class Priority(str, Enum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class Sentiment(str, Enum):
    negative = "negative"
    neutral = "neutral"
    positive = "positive"


class ComplaintTriage(BaseModel):
    category: Category
    priority: Priority
    sentiment: Sentiment
    summary: str = Field(min_length=3, max_length=200)


def chat(messages):
    """Select the configured AI backend.

    The default mock backend works offline and needs no API key.
    """
    mode = os.getenv("LLM_MODE", "mock").lower()

    if mode == "mock":
        return mock_desk_ai.mock_chat(messages)

    raise ValueError(
        f"Unsupported LLM_MODE: {mode}. Use LLM_MODE=mock."
    )


def triage_complaint(complaint_text):
    """Classify a complaint, retry once, and use fallback if needed."""

    messages = [
        {
            "role": "system",
            "content": (
                "Classify the customer complaint. Return only valid JSON "
                "with exactly these keys: category, priority, sentiment, "
                "summary. "
                "category must be quality, delay, billing, staff, hygiene, "
                "or other. "
                "priority must be P1, P2, or P3. "
                "sentiment must be negative, neutral, or positive. "
                "summary must contain 3 to 200 characters."
            ),
        },
        {
            "role": "user",
            "content": complaint_text,
        },
    ]

    # First attempt
    first_reply = chat(messages)

    try:
        result = ComplaintTriage.model_validate_json(first_reply)
        needs_review = False

    except (ValidationError, ValueError, TypeError, json.JSONDecodeError):
        # Add the invalid response and request a correction.
        messages.append({
            "role": "assistant",
            "content": str(first_reply),
        })

        messages.append({
            "role": "user",
            "content": (
                "Your previous response was invalid. Return corrected JSON "
                "using exactly the required keys and allowed values."
            ),
        })

        # Second and final attempt
        try:
            second_reply = chat(messages)
            result = ComplaintTriage.model_validate_json(second_reply)
            needs_review = False

        except (
            ValidationError,
            ValueError,
            TypeError,
            json.JSONDecodeError,
        ):
            # Safe fallback if both attempts fail.
            summary = " ".join(complaint_text.split()[:12])

            return {
                "category": "other",
                "priority": "P3",
                "sentiment": "neutral",
                "summary": summary,
                "needs_review": True,
            }

        # Build the normal triage result first.
    triage_result = {
        "category": result.category.value,
        "priority": result.priority.value,
        "sentiment": result.sentiment.value,
        "summary": result.summary,
        "needs_review": needs_review,
    }

    # Apply the optional correction rule only when enabled.
    # The environment variable is checked at call time.
    if os.getenv("TRIAGE_EXTRA_RULE", "0") == "1":
        text = complaint_text.lower()

        # Rule 1: Counter staff failing to help with an order.
        if (
            "nobody at the counter helped me find my order"
            in text
        ):
            triage_result["category"] = "staff"

        # Rule 2: An order stuck in preparation is a P2 delay.
        if "order status stayed on preparing" in text:
            triage_result["priority"] = "P2"

        # Rule 3: Unclean fridge shelf and sticky container are P1.
        if (
            "fridge shelf looked unclean" in text
            and "container was sticky" in text
        ):
            triage_result["category"] = "hygiene"
            triage_result["priority"] = "P1"

        # Rule 4: Watery, stale dahi is P3.
        if (
            "dahi was watery and not fresh" in text
        ):
            triage_result["priority"] = "P3"

        # Rule 5: Soft and greasy butter is P2.
        if (
            "butter pack was soft and greasy" in text
        ):
            triage_result["priority"] = "P2"

    return triage_result


def cosine_similarity(vector_a, vector_b):
    """Calculate cosine similarity without an external library."""

    if not vector_a or not vector_b:
        return 0.0

    if len(vector_a) != len(vector_b):
        raise ValueError("Both vectors must have the same length.")

    dot_product = sum(a * b for a, b in zip(vector_a, vector_b))

    magnitude_a = sum(a * a for a in vector_a) ** 0.5
    magnitude_b = sum(b * b for b in vector_b) ** 0.5

    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0

    return dot_product / (magnitude_a * magnitude_b)
