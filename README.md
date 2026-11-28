# AI Ticket Triage Assistant

A small prototype (a "spike") that tests one question: **can an LLM read a support ticket thread and suggest a priority and a short summary, so agents can triage faster?**

Built for the proMX campus placement assignment. The accompanying feasibility note is a short PowerPoint deck.

---

## What it does

- **Ticket management:** create tickets and store customer details and conversations (SQLite).
- **Email validation:** rejects badly formatted emails with a clear error, then checks the domain against the DISIFY API to flag disposable or spam domains. If the API is down, the ticket is still created.
- **AI triage:** when a customer replies, Gemini writes a short summary of the thread and suggests a priority (Low / Medium / High / Urgent), with a reason and a human-review flag.
- **Reply handling:** updates the reply count and last-activity time, and reopens a closed ticket when a customer replies.
- **Agent notification (simulated):** prints a notification with the ticket subject, a reply snippet and the updated priority.
- **Cost estimate:** records an approximate AI cost per synthesis from token usage.
- **Dashboard:** Streamlit UI with a ticket inbox, search, summary cards, and tabs for conversation, AI assessment and customer details.

## Tech stack and why

| Component | Choice | Why |
| --- | --- | --- |
| UI | Streamlit | Fast to build and easy to run for a prototype |
| Backend | Python | Simple, and has good libraries for APIs and AI |
| Database | SQLite | No database server to set up; fine at prototype scale |
| AI model | Google Gemini 2.5 Flash (free tier) | Fast and low cost for summaries and priority suggestions |
| Email format check | `email-validator` | Reliable syntax validation |
| Domain check | DISIFY API (no key needed) | Free disposable-domain check |
| Tests | Pytest | Standard Python testing |

## Project structure

```
ai-ticket-triage-assistant/
├── app.py                         # Streamlit UI
├── database.py                    # SQLite setup
├── models.py                      # Data models
├── services/
│   ├── ticket_service.py          # Ticket and reply logic
│   ├── ai_service.py              # Gemini summary and priority
│   ├── email_validator.py         # Email format and domain checks
│   └── notification_service.py    # Simulated agent notification
├── tests/
│   └── test_basic.py              # Pytest tests
├── docs/                          # Documentation
├── requirements.txt
├── .env.example                   # Template for your API key
└── README.md
```

## How it works

1. A customer ticket is submitted (subject, email, product area, issue description).
2. The email format is validated, then the domain is checked with DISIFY. A failed check never blocks the ticket.
3. The ticket and first message are saved in SQLite.
4. **Customer reply:** update reply count and last activity, reopen the ticket if it was closed, call Gemini for the summary, priority and review flag, then print the agent notification.
5. **Agent reply:** save the reply only. No AI call.

**Why agent replies don't trigger AI:** the agent has already read the ticket, so another call would add cost and noise without adding information.

## Data model

**Ticket:** subject, customer email, product area (Billing / Bug / Feature Request / Account), status (Open / Closed, default Open), domain flag, reply count, last activity, priority (computed), AI summary (computed), priority reason (computed), review required (computed), AI status, synthesis cost (computed).

**Reply:** ticket (foreign key), sender type (Customer / Agent), message, created timestamp.

## Prompt design

- **Role-based prompt:** Gemini is told to act as a customer support assistant.
- **Zero-shot:** clear instructions and definitions of the four priority levels, with no example tickets (there was no labelled dataset to use).
- **Impact and urgency:** the model assesses both before recommending a priority.
- **Structured JSON output:** so the application can validate the response before saving it.
- **Human review:** required when the model cannot assess an issue confidently.

Generic prompts can give inconsistent priorities. Few-shot examples from real tickets would be the first improvement.

## Setup

**Requirements:** Python 3.10 or newer, and a free Gemini API key from [Google AI Studio](https://aistudio.google.com/).

```bash
# 1. Clone the repo
git clone https://github.com/palakchaudhary03/Ticket-Triage-Assistant.git
cd Ticket-Triage-Assistant

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Add your API key (never commit this file)
cp .env.example .env             # Windows: copy .env.example .env
# then edit .env and set: GEMINI_API_KEY=your-key-here

# 5. Run the app
streamlit run app.py
```

The SQLite database is created automatically on first run.

## Running the tests

```bash
pytest
```

## Assumptions

- Free or public APIs and free-tier model access only. No secrets are stored in the repo; the API key is read from an environment variable.
- The DISIFY check is a hint, not a block: if it fails or times out, the ticket is still created.
- Agent notifications are simulated by printing or logging. There is no real email or chat alert.
- The synthesis cost is an **estimated paid-tier equivalent** based on token usage, not an actual charge on the free tier.
- All data is test data. This is a prototype, not production software.

## Limitations

- AI priorities can be wrong or inconsistent, so human review matters, especially for urgent security or billing issues.
- Keyword rules for critical terms are an extra safeguard, not a guarantee.
- SQLite and sequential AI calls will not handle high volumes. 10,000 tickets a day is a future target and has not been tested.

## If this goes ahead

- **AI and prompts:** few-shot examples, a short reason and confidence score, versioned prompts tested on a fixed ticket set.
- **Platform and scale:** PostgreSQL, a background queue for AI calls, retries, rate-limit handling, monitoring and load tests.
- **Security and trust:** login, roles, audit logs, removing personal data before AI calls, human review for critical incidents.
- **Product and clients:** integrations with existing ticket and CRM tools, agents correcting priorities to track accuracy, a manager dashboard.

## AI usage disclosure

AI coding assistants were used during development. Claude (Anthropic) was used for UI styling and layout, and for drafting this README and the presentation. Gemini 2.5 Flash is used inside the application for ticket summaries and priority suggestions.

## Author

Palak Chaudhary · [github.com/palakchaudhary03](https://github.com/palakchaudhary03)
