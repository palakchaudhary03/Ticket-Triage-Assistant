# Feasibility Note — Ticket Triage Assistant

## Recommendation
Conditional go for a controlled pilot; do not ship the prototype as-is to real customer tickets.

## Highest-risk failure mode
A high-impact billing or service-disruption issue is incorrectly suggested as Low and is buried in the queue.

## How to catch it before customer harm
Build a human-labelled evaluation set; measure urgent recall and false-Low rate; test ambiguous and adversarial ticket wording; require human review for uncertain/critical cases; run in shadow mode before enabling operational use.

## Scale check: 10,000 tickets/day
Likely early constraints: SQLite write concurrency, synchronous LLM latency, provider quotas/rate limits, bursts and repeated thread synthesis.

Production direction: PostgreSQL or Dataverse, background queue and workers, bounded retries with backoff, idempotency, monitoring, rate controls and incremental thread summarisation.

## Design decisions
1. Streamlit/Python/SQLite for a fast local proof of concept.
2. Hybrid LLM suggestions and deterministic business safeguards.
3. Human remains accountable for final priority.
4. External API failures do not block ticket/reply persistence.
5. Modular provider and storage layers to support production replacement.
