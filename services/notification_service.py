def notify_agent(subject: str, reply_snippet: str, priority: str) -> str:
    message = (
        f"[AGENT NOTIFICATION] Ticket: {subject} | "
        f"New reply: {reply_snippet[:160]} | Updated priority: {priority}"
    )
    print(message)
    return message
