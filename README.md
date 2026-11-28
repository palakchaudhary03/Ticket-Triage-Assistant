# AI Ticket Triage Assistant

A small proof-of-concept application for AI-assisted support ticket triage. It stores tickets and replies, validates customer email addresses, enriches the email domain with a disposable-domain check, and uses Gemini to suggest a conversation summary and priority.

## Scope

- Create tickets with Subject, Customer Email, Product Area and default Open status.
- Reject invalid email formats locally.
- Call DISIFY for a disposable-domain signal. If the service is unavailable, ticket creation continues with an Unknown flag.
- Store Customer and Agent replies.
- Update reply count and last-activity timestamp for every reply.
- Reopen a Closed ticket when a Customer replies.
- Trigger AI synthesis only for Customer replies.
- Save summary, suggested priority and approximate synthesis cost.
- Print a simulated agent notification.

This is a prototype, not a production support platform. AI priority is advisory and must be reviewed by a human.

## Requirements

- Python 3.10+
- A Gemini API key for live AI synthesis (the app still runs without one using a clearly labelled fallback result).

## Setup

```bash
python -m venv .venv
```

Activate the environment:

Windows PowerShell:
```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:
```bash
source .venv/bin/activate
```

Install packages:

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your Gemini API key. Never commit `.env`.

Run:

```bash
streamlit run app.py
```

The SQLite database `tickets.db` is created automatically on first run.

## Tests

```bash
pytest
```

## Priority approach

The AI assesses impact and urgency using the definitions in the prompt. A small deterministic safeguard escalates a few explicit critical signals and requires agent review. These are illustrative rules; a real client must approve its own severity definitions and escalation policy.

## Cost assumptions

The app records token counts returned by the API where available and calculates an approximate production-equivalent cost using configurable rates in `.env`. Free-tier actual charges may be zero. Verify current model pricing before relying on the estimate.

## Limitations and production considerations

- SQLite is suitable for a small local spike, not a high-concurrency production workload.
- AI calls are synchronous in this prototype.
- Free-tier model quotas and terms can change.
- Synthetic data only: do not submit real customer data without privacy, security and provider approval.
- Before production, add authentication/authorization, audit logging, monitoring, robust retries, a background queue, a production database, and evaluation against human-labelled tickets.
- The deterministic critical-signal rules are examples, not a substitute for client-approved policy.

## AI coding assistant disclosure

AI coding assistance (ChatGPT) was used to help draft and structure parts of this prototype. The project owner should review, run, test and understand all code before submission.
