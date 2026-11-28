
from datetime import datetime, timezone

from database import get_connection

from services.email_validator import (
    validate_customer_email,
    check_domain_flag,
)

from services.ai_service import synthesize_thread
from services.notification_service import notify_agent


VALID_PRODUCT_AREAS = {
    "Billing",
    "Bug",
    "Feature Request",
    "Account",
}

VALID_SENDERS = {"Customer", "Agent"}

CRITICAL_SIGNALS = [
    "data breach",
    "security breach",
    "multiple customers charged",
    "charged multiple times",
    "system-wide outage",
    "all users are unable",
    "data loss",
]


def _now():
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def _build_ai_fallback(error_type="Unexpected AI error"):
    """Provide a safe fallback when AI synthesis fails."""
    return {
        "status": f"AI synthesis failed: {error_type}",
        "summary": (
            "AI synthesis could not be completed. "
            "Manual review required."
        ),
        "priority": "Medium",
        "estimated_cost_usd": 0.0,
        "reason": "AI assessment unavailable. Manual review required.",
        "impact": "Unassessed",
        "urgency": "Unassessed",
        "review_required": True,
        "input_tokens": 0,
        "output_tokens": 0,
    }


def _process_customer_message(ticket_id, latest_message):
    """
    Synthesize the customer conversation, save the AI assessment,
    and notify the agent.

    This runs only after the customer message has been committed.
    """

    ticket = get_ticket(ticket_id)

    if ticket is None:
        raise ValueError("Ticket not found.")

    try:
        ai_result = synthesize_thread(
            ticket["subject"],
            ticket["product_area"],
            ticket["replies"],
        )

        required_fields = [
            "status",
            "summary",
            "priority",
            "estimated_cost_usd",
        ]

        if not isinstance(ai_result, dict):
            raise ValueError("AI response must be a dictionary.")

        if any(
            field not in ai_result
            for field in required_fields
        ):
            raise ValueError("AI response is missing required fields.")

        if ai_result["priority"] not in {
            "Low", "Medium", "High", "Urgent"
        }:
            raise ValueError("AI returned an invalid priority.")

        if not isinstance(ai_result["summary"], str):
            raise ValueError("AI returned an invalid summary.")

    except Exception as exc:
        print("TICKET AI ERROR:", repr(exc))
        ai_result = _build_ai_fallback(type(exc).__name__)

    # Check customer messages for critical signals.
    customer_messages = [
        reply["message"].lower()
        for reply in ticket["replies"]
        if reply["sender_type"] == "Customer"
    ]

    customer_conversation = " ".join(customer_messages)

    detected_signals = [
        signal
        for signal in CRITICAL_SIGNALS
        if signal in customer_conversation
    ]

    # Critical signals may escalate priority, never downgrade it.
    if detected_signals:
        ai_result["priority"] = "Urgent"
        ai_result["review_required"] = True

        ai_result["reason"] = (
            "Critical customer signal detected: "
            f"{', '.join(detected_signals)}. "
            "Urgent priority and human review required."
        )

    priority = ai_result["priority"]

    review_required = bool(
        ai_result.get("review_required", False)
    )

    priority_reason = ai_result.get(
        "reason",
        "No priority explanation provided.",
    )

    ai_status = ai_result["status"]

    ai_error = (
        ai_status
        if ai_status.startswith("AI synthesis failed:")
        else None
    )

    # Persist AI assessment separately from the saved reply.
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE tickets
            SET priority = ?,
                ai_summary = ?,
                synthesis_cost = ?,
                ai_error = ?,
                ai_status = ?,
                priority_reason = ?,
                review_required = ?
            WHERE id = ?
            """,
            (
                priority,
                ai_result["summary"],
                ai_result.get("estimated_cost_usd", 0.0),
                ai_error,
                ai_status,
                priority_reason,
                int(review_required),
                ticket_id,
            ),
        )

    notification_priority = priority

    if review_required:
        notification_priority += " | Manual review required"

    notification = notify_agent(
        ticket["subject"],
        latest_message,
        notification_priority,
    )

    return {
        "ai_status": ai_status,
        "notification": notification,
        "ai_result": ai_result,
    }


def create_ticket(
    subject,
    customer_email,
    product_area,
    initial_message=None,
):
    """
    Create a ticket and optionally save its first customer message.

    Ticket and initial message are saved atomically.
    AI synthesis runs only after the transaction succeeds.

    Returns:
        (ticket_id, domain_flag, result)
    """

    subject = subject.strip() if subject else ""

    if not subject:
        raise ValueError("Ticket subject cannot be empty.")

    if product_area not in VALID_PRODUCT_AREAS:
        raise ValueError("Invalid product area.")

    if initial_message is not None:
        initial_message = initial_message.strip()

        if not initial_message:
            raise ValueError(
                "Initial customer message cannot be empty."
            )

    customer_email = validate_customer_email(customer_email)

    try:
        domain_flag = check_domain_flag(customer_email)
    except Exception:
        domain_flag = "Unknown (check unavailable)"

    timestamp = _now()

    # Save ticket and initial reply in one transaction.
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO tickets (
                subject,
                customer_email,
                product_area,
                domain_flag,
                reply_count,
                last_activity
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                subject,
                customer_email,
                product_area,
                domain_flag,
                1 if initial_message else 0,
                timestamp if initial_message else None,
            ),
        )

        ticket_id = cursor.lastrowid

        if initial_message:
            conn.execute(
                """
                INSERT INTO replies (
                    ticket_id,
                    sender_type,
                    message,
                    created_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    ticket_id,
                    "Customer",
                    initial_message,
                    timestamp,
                ),
            )

    # Run AI only after the database transaction succeeds.
    result = None

    if initial_message:
        result = _process_customer_message(
            ticket_id,
            initial_message,
        )

    return ticket_id, domain_flag, result


def list_tickets():
    """Return all tickets, newest activity first."""

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM tickets
            ORDER BY
                COALESCE(last_activity, created_at) DESC,
                id DESC
            """
        ).fetchall()

    return [dict(row) for row in rows]


def get_ticket(ticket_id):
    """Return a ticket and its conversation history."""

    with get_connection() as conn:
        ticket = conn.execute(
            "SELECT * FROM tickets WHERE id = ?",
            (ticket_id,),
        ).fetchone()

        if ticket is None:
            return None

        replies = conn.execute(
            """
            SELECT *
            FROM replies
            WHERE ticket_id = ?
            ORDER BY created_at ASC, id ASC
            """,
            (ticket_id,),
        ).fetchall()

    result = dict(ticket)
    result["replies"] = [
        dict(reply) for reply in replies
    ]

    return result


def update_status(ticket_id, status):
    """Update a ticket's Open or Closed status."""

    if status not in {"Open", "Closed"}:
        raise ValueError("Invalid ticket status.")

    with get_connection() as conn:
        cursor = conn.execute(
            """
            UPDATE tickets
            SET status = ?
            WHERE id = ?
            """,
            (status, ticket_id),
        )

        if cursor.rowcount == 0:
            raise ValueError("Ticket not found.")


def add_reply(ticket_id, sender_type, message):
    """Add a customer or agent reply to an existing ticket."""

    if sender_type not in VALID_SENDERS:
        raise ValueError("Invalid sender type.")

    message = message.strip() if message else ""

    if not message:
        raise ValueError("Reply message cannot be empty.")

    timestamp = _now()

    # Save the reply before calling AI.
    with get_connection() as conn:
        ticket = conn.execute(
            "SELECT * FROM tickets WHERE id = ?",
            (ticket_id,),
        ).fetchone()

        if ticket is None:
            raise ValueError("Ticket not found.")

        conn.execute(
            """
            INSERT INTO replies (
                ticket_id,
                sender_type,
                message,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                ticket_id,
                sender_type,
                message,
                timestamp,
            ),
        )

        if sender_type == "Customer":
            conn.execute(
                """
                UPDATE tickets
                SET reply_count = reply_count + 1,
                    last_activity = ?,
                    status = 'Open'
                WHERE id = ?
                """,
                (timestamp, ticket_id),
            )

        else:
            conn.execute(
                """
                UPDATE tickets
                SET reply_count = reply_count + 1,
                    last_activity = ?
                WHERE id = ?
                """,
                (timestamp, ticket_id),
            )

    # Agent replies do not trigger AI synthesis.
    if sender_type == "Agent":
        return {
            "ai_status": None,
            "notification": None,
            "ai_result": None,
        }

    return _process_customer_message(
        ticket_id,
        message,
    )
