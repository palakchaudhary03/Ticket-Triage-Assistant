
import pytest
from unittest.mock import Mock

import database
from services import ticket_service
from services.ai_service import synthesize_thread
from services.email_validator import (
    validate_customer_email,
    check_domain_flag,
)


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):
    """Create a separate temporary database for each workflow test."""
    test_db_path = tmp_path / "test_tickets.db"
    monkeypatch.setattr(database, "DB_PATH", test_db_path)
    database.init_db()


# --------------------------------------------------
# EMAIL VALIDATION TESTS
# --------------------------------------------------

def test_valid_email_is_normalized():
    assert (
        validate_customer_email("Test@example.com")
        == "Test@example.com"
    )


def test_invalid_email_is_rejected():
    with pytest.raises(ValueError):
        validate_customer_email("not-an-email")


def test_disposable_email_is_detected(monkeypatch):
    mock_response = Mock()
    mock_response.json.return_value = {
        "format": True,
        "disposable": True,
    }
    mock_response.raise_for_status.return_value = None

    monkeypatch.setattr(
        "services.email_validator.requests.get",
        lambda *args, **kwargs: mock_response,
    )

    assert (
        check_domain_flag("test@mailinator.com")
        == "Disposable"
    )


def test_api_failure_does_not_block_enrichment(monkeypatch):
    def simulate_api_failure(*args, **kwargs):
        raise Exception("API unavailable")

    monkeypatch.setattr(
        "services.email_validator.requests.get",
        simulate_api_failure,
    )

    assert (
        check_domain_flag("test@example.com")
        == "Unknown (check unavailable)"
    )


# --------------------------------------------------
# EXISTING TICKET WORKFLOW TESTS
# --------------------------------------------------

def test_agent_reply_does_not_trigger_ai(
    isolated_database, monkeypatch
):
    monkeypatch.setattr(
        ticket_service,
        "check_domain_flag",
        lambda email: "Not disposable",
    )

    ticket_id, _, _ = ticket_service.create_ticket(
        "Test agent reply",
        "agent-test@example.com",
        "Account",
    )

    def ai_should_not_run(*args, **kwargs):
        raise AssertionError("AI should not run for Agent replies")

    monkeypatch.setattr(
        ticket_service,
        "synthesize_thread",
        ai_should_not_run,
    )

    result = ticket_service.add_reply(
        ticket_id,
        "Agent",
        "I am checking this issue.",
    )

    assert result["ai_status"] is None
    assert result["notification"] is None

    ticket = ticket_service.get_ticket(ticket_id)

    assert ticket["reply_count"] == 1
    assert len(ticket["replies"]) == 1
    assert ticket["replies"][0]["sender_type"] == "Agent"


def test_customer_reply_reopens_closed_ticket_and_triggers_ai(
    isolated_database, monkeypatch
):
    monkeypatch.setattr(
        ticket_service,
        "check_domain_flag",
        lambda email: "Not disposable",
    )

    ticket_id, _, _ = ticket_service.create_ticket(
        "Test customer reopening",
        "customer-test@example.com",
        "Billing",
    )

    ticket_service.update_status(ticket_id, "Closed")

    def fake_synthesis(subject, product_area, replies):
        return {
            "status": "Completed",
            "summary": "Customer reports a billing issue.",
            "priority": "High",
            "estimated_cost_usd": 0.0001,
            "reason": "Billing issue needs attention.",
            "review_required": False,
        }

    monkeypatch.setattr(
        ticket_service,
        "synthesize_thread",
        fake_synthesis,
    )

    result = ticket_service.add_reply(
        ticket_id,
        "Customer",
        "I was charged twice for my subscription.",
    )

    ticket = ticket_service.get_ticket(ticket_id)

    assert ticket["status"] == "Open"
    assert ticket["reply_count"] == 1
    assert result["ai_status"] == "Completed"
    assert ticket["ai_summary"] == (
        "Customer reports a billing issue."
    )
    assert ticket["priority"] == "High"
    assert result["notification"] is not None


def test_critical_customer_signal_escalates_priority(
    isolated_database, monkeypatch
):
    monkeypatch.setattr(
        ticket_service,
        "check_domain_flag",
        lambda email: "Not disposable",
    )

    ticket_id, _, _ = ticket_service.create_ticket(
        "Security incident",
        "security-test@example.com",
        "Account",
    )

    def fake_synthesis(subject, product_area, replies):
        return {
            "status": "Completed",
            "summary": "Customer reports a security incident.",
            "priority": "Low",
            "estimated_cost_usd": 0.0001,
            "reason": "Initial AI assessment.",
            "review_required": False,
        }

    monkeypatch.setattr(
        ticket_service,
        "synthesize_thread",
        fake_synthesis,
    )

    ticket_service.add_reply(
        ticket_id,
        "Customer",
        "We have experienced a data breach.",
    )

    ticket = ticket_service.get_ticket(ticket_id)

    assert ticket["priority"] == "Urgent"


# --------------------------------------------------
# GEMINI FALLBACK TESTS
# --------------------------------------------------

def test_ai_fallback_when_api_key_is_missing(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    thread = [
        {
            "sender_type": "Customer",
            "message": "I cannot access my billing dashboard.",
        }
    ]

    result = synthesize_thread(
        "Billing dashboard issue",
        "Billing",
        thread,
    )

    assert result["priority"] == "Medium"
    assert result["review_required"] is True
    assert result["estimated_cost_usd"] == 0.0
    assert result["status"] == "AI unavailable; fallback saved"


def test_ai_fallback_when_gemini_fails(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def simulate_gemini_failure(*args, **kwargs):
        raise RuntimeError("Simulated Gemini failure")

    monkeypatch.setattr(
        "services.ai_service.genai.Client",
        simulate_gemini_failure,
    )

    thread = [
        {
            "sender_type": "Customer",
            "message": "I cannot access my account.",
        }
    ]

    result = synthesize_thread(
        "Account access issue",
        "Account",
        thread,
    )

    assert result["priority"] == "Medium"
    assert result["review_required"] is True
    assert result["estimated_cost_usd"] == 0.0
    assert "RuntimeError" in result["status"]


def test_unexpected_ai_error_does_not_lose_customer_reply(
    isolated_database, monkeypatch
):
    monkeypatch.setattr(
        ticket_service,
        "check_domain_flag",
        lambda email: "Not disposable",
    )

    ticket_id, _, _ = ticket_service.create_ticket(
        "Unexpected AI error",
        "customer@example.com",
        "Billing",
    )

    def simulate_unexpected_error(*args, **kwargs):
        raise RuntimeError("Unexpected failure")

    monkeypatch.setattr(
        ticket_service,
        "synthesize_thread",
        simulate_unexpected_error,
    )

    result = ticket_service.add_reply(
        ticket_id,
        "Customer",
        "I was charged twice.",
    )

    ticket = ticket_service.get_ticket(ticket_id)

    assert ticket["reply_count"] == 1
    assert len(ticket["replies"]) == 1
    assert ticket["replies"][0]["message"] == "I was charged twice."
    assert ticket["priority"] == "Medium"
    assert ticket["ai_summary"] == (
        "AI synthesis could not be completed. Manual review required."
    )
    assert "RuntimeError" in ticket["ai_error"]
    assert result["notification"] is not None
    assert "Manual review required" in result["notification"]
    assert result["ai_status"] == "AI synthesis failed: RuntimeError"


# --------------------------------------------------
# NEW INITIAL TICKET CREATION TESTS
# --------------------------------------------------

def test_create_ticket_saves_initial_customer_message(
    isolated_database, monkeypatch
):
    monkeypatch.setattr(
        ticket_service,
        "check_domain_flag",
        lambda email: "Not disposable",
    )

    def fake_synthesis(subject, product_area, replies):
        assert subject == "Initial billing issue"
        assert product_area == "Billing"
        assert len(replies) == 1
        assert replies[0]["sender_type"] == "Customer"
        assert replies[0]["message"] == "I was charged twice."

        return {
            "status": "Completed",
            "summary": "Customer reports a duplicate charge.",
            "priority": "High",
            "estimated_cost_usd": 0.0001,
            "reason": "Duplicate charge reported.",
            "review_required": False,
        }

    monkeypatch.setattr(
        ticket_service,
        "synthesize_thread",
        fake_synthesis,
    )

    ticket_id, domain_flag, result = ticket_service.create_ticket(
        "Initial billing issue",
        "customer@example.com",
        "Billing",
        initial_message="I was charged twice.",
    )

    ticket = ticket_service.get_ticket(ticket_id)

    assert domain_flag == "Not disposable"
    assert result["ai_status"] == "Completed"
    assert ticket["reply_count"] == 1
    assert len(ticket["replies"]) == 1
    assert ticket["replies"][0]["sender_type"] == "Customer"
    assert ticket["replies"][0]["message"] == "I was charged twice."
    assert ticket["priority"] == "High"
    assert ticket["ai_summary"] == (
        "Customer reports a duplicate charge."
    )
    assert ticket["ai_status"] == "Completed"


def test_initial_message_is_saved_when_ai_fails(
    isolated_database, monkeypatch
):
    monkeypatch.setattr(
        ticket_service,
        "check_domain_flag",
        lambda email: "Not disposable",
    )

    def simulate_ai_failure(*args, **kwargs):
        raise RuntimeError("Simulated Gemini failure")

    monkeypatch.setattr(
        ticket_service,
        "synthesize_thread",
        simulate_ai_failure,
    )

    ticket_id, _, result = ticket_service.create_ticket(
        "Initial account issue",
        "customer@example.com",
        "Account",
        initial_message="I cannot access my account.",
    )

    ticket = ticket_service.get_ticket(ticket_id)

    assert result["ai_status"] == "AI synthesis failed: RuntimeError"
    assert ticket is not None
    assert ticket["reply_count"] == 1
    assert len(ticket["replies"]) == 1
    assert ticket["replies"][0]["message"] == (
        "I cannot access my account."
    )
    assert ticket["priority"] == "Medium"
    assert ticket["review_required"] == 1
    assert "RuntimeError" in ticket["ai_error"]


def test_ticket_and_initial_message_are_created_atomically(
    isolated_database, monkeypatch
):
    monkeypatch.setattr(
        ticket_service,
        "check_domain_flag",
        lambda email: "Not disposable",
    )

    # Simulate a database failure when inserting the initial reply.
    with database.get_connection() as conn:
        conn.execute(
            """
            CREATE TRIGGER reject_initial_reply
            BEFORE INSERT ON replies
            BEGIN
                SELECT RAISE(ABORT, 'Simulated reply insert failure');
            END;
            """
        )

    with pytest.raises(Exception):
        ticket_service.create_ticket(
            "Atomic creation test",
            "customer@example.com",
            "Billing",
            initial_message="Please investigate my payment.",
        )

    # The ticket insert must also have rolled back.
    with database.get_connection() as conn:
        ticket_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM tickets
            WHERE subject = ?
            """,
            ("Atomic creation test",),
        ).fetchone()[0]

    assert ticket_count == 0
