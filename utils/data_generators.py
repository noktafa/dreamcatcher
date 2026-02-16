import random
import string


CUSTOMER_IDS = [f"C{i:03d}" for i in range(1, 51)]
CURRENCIES = ["TRY", "USD", "EUR"]


def random_order(customer_id: str | None = None) -> dict:
    """Generate a random valid order payload."""
    return {
        "customer_id": customer_id or random.choice(CUSTOMER_IDS),
        "amount": round(random.uniform(10.0, 5000.0), 2),
        "currency": random.choice(CURRENCIES),
    }


def random_orders(count: int) -> list[dict]:
    """Generate a batch of random valid orders."""
    return [random_order() for _ in range(count)]


def invalid_order_missing_field() -> dict:
    """Order with missing required field."""
    return {"amount": 100.0, "currency": "TRY"}


def invalid_order_negative_amount() -> dict:
    """Order with negative amount."""
    return {"customer_id": "C999", "amount": -50.0, "currency": "TRY"}


def invalid_order_bad_type() -> dict:
    """Order with wrong field types."""
    return {"customer_id": 12345, "amount": "not_a_number", "currency": "TRY"}


def unique_customer_id() -> str:
    """Generate a unique customer ID for isolation."""
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"TEST_{suffix}"
