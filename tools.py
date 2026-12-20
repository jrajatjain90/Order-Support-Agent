from langchain_core.tools import tool
from db import run_query, CATALOG, SCHEMA
import uuid


@tool
def get_order_details(order_id: str) -> str:
    """Get customer, city, amount, status and return info for one order id like O001."""
    rows = run_query(
        f"""SELECT order_id, customer, city, amount, status, reason, days_to_resolve
            FROM {CATALOG}.{SCHEMA}.orders_returns WHERE order_id = ?""",
        [order_id],
    )
    return str(rows) if rows else "Order not found"


@tool
def get_city_summary(city: str) -> str:
    """Get total orders, delivered revenue, average discount and returns for a city."""
    rows = run_query(
        f"""SELECT * FROM {CATALOG}.{SCHEMA}.city_summary
            WHERE lower(city) = lower(?)""",
        [city],
    )
    return str(rows) if rows else "City not found"


@tool
def get_customer_orders(customer: str) -> str:
    """Get all orders with running total for a customer name like 'Amit Shah'."""
    rows = run_query(
        f"""SELECT order_id, order_date, amount, order_rank, prev_amount, running_total
            FROM {CATALOG}.{SCHEMA}.customer_orders
            WHERE lower(customer) = lower(?) ORDER BY order_date""",
        [customer],
    )
    return str(rows) if rows else "Customer not found"


@tool
def issue_refund(order_id: str, reason: str) -> str:
    """Issue a refund for a delivered or returned order. Needs the order id and a short reason."""
    orders = run_query(
        f"SELECT amount, status FROM {CATALOG}.{SCHEMA}.orders_clean WHERE order_id = ?",
        [order_id],
    )
    if not orders:
        return "Order not found"
    if orders[0]["status"] not in ("delivered", "returned"):
        return f"Order is {orders[0]['status']}, not eligible for refund"

    existing = run_query(
        f"SELECT refund_id FROM {CATALOG}.{SCHEMA}.refunds WHERE order_id = ?",
        [order_id],
    )
    if existing:
        return "A refund was already issued for this order"

    refund_id = "RF" + uuid.uuid4().hex[:6].upper()
    run_query(
        f"""INSERT INTO {CATALOG}.{SCHEMA}.refunds
            VALUES (?, ?, ?, ?, current_timestamp())""",
        [refund_id, order_id, orders[0]["amount"], reason],
    )
    return f"Refund {refund_id} issued for order {order_id}, amount {orders[0]['amount']} INR"    