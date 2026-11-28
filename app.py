import html
from datetime import datetime

import streamlit as st

from database import init_db
from services.ticket_service import (
    create_ticket,
    list_tickets,
    get_ticket,
    add_reply,
    update_status,
)

# --------------------------------------------------
# Page configuration
# --------------------------------------------------

st.set_page_config(
    page_title="AI Ticket Triage Assistant",
    layout="wide",
)

# --------------------------------------------------
# Styling
# --------------------------------------------------

# Innermost bordered container only (skips outer wrappers that contain other wrappers).
_CARD = (
    'div[data-testid="stVerticalBlockBorderWrapper"]'
    ':has(.ticket-card-marker)'
    ':not(:has(div[data-testid="stVerticalBlockBorderWrapper"]))'
)
_CARD_SELECTED = (
    'div[data-testid="stVerticalBlockBorderWrapper"]'
    ':has(.ticket-selected-marker)'
    ':not(:has(div[data-testid="stVerticalBlockBorderWrapper"]))'
)

st.markdown(
    """
    <style>
        :root {
            --ivory: #F7F8F4; --panel: #FFFFFF; --sidebar: #EEF2EB;
            --forest: #426B50; --forest-dark: #294936; --ink: #26372E;
            --muted: #55655A; --line: #DDE5DC;
        }
        .stApp { background: var(--ivory); color: var(--ink); }
        .block-container {
            padding-top: 4.2rem;
            padding-bottom: 3rem;
            max-width: 1760px;
            overflow: visible;
        }
        [data-testid="stSidebar"] {
            background: var(--sidebar); border-right: 1px solid var(--line);
            min-width: 340px; max-width: 340px;
        }

        /* ---------- Typography ---------- */
        .main-header {
            display: block;
            overflow: visible;
            padding: .12em 0 .08em;
            font-size: 2.05rem;
            line-height: 1.35;
            font-weight: 760;
            color: var(--forest-dark);
            letter-spacing: -0.035em;
            margin: 0 0 .1rem;
        }
        .sub-header { color: var(--muted); font-size: .98rem; margin-bottom: 1.6rem; }
        .section-kicker {
            color: var(--forest); text-transform: uppercase; letter-spacing: .09em;
            font-size: .72rem; font-weight: 750; margin-bottom: .2rem;
        }
        h2, h3, h4 {
            color: #203B2B !important;
            letter-spacing: -.02em;
        }
        .ticket-title {
            color: #203B2B !important;
            font-weight: 780;
            font-size: 1.85rem;
            line-height: 1.25;
            margin: 0 0 1rem;
            padding: 0;
        }
        /* Stronger secondary text */
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p {
            color: var(--muted) !important;
        }

        /* ---------- Metrics ---------- */
        div[data-testid="stMetric"] {
            background: var(--panel); border: 1px solid var(--line); padding: 15px 17px;
            border-radius: 12px; box-shadow: 0 2px 7px rgba(38,55,46,.035);
        }
        div[data-testid="stMetricLabel"] { color: var(--muted); font-weight: 650; }
        div[data-testid="stMetricValue"] { color: var(--forest-dark); font-weight: 760; }

        /* ---------- Panels & inputs ---------- */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: var(--panel); border: 1px solid var(--line); border-radius: 13px;
            box-shadow: 0 2px 8px rgba(38,55,46,.025);
        }
        div[data-testid="stTextInput"] input, div[data-testid="stTextArea"] textarea,
        div[data-testid="stSelectbox"] > div > div {
            background: #fff; border-radius: 8px; border-color: #D5DED5;
        }
        div.stButton > button, div.stFormSubmitButton > button {
            border-radius: 9px; font-weight: 650; min-height: 2.55rem; border-color: #C8D5C9;
        }
        div[data-testid="stFormSubmitButton"] button,
        div.stFormSubmitButton > button[kind="primary"],
        div.stButton > button[kind="primary"] {
            background: #426B50 !important;
            border-color: #426B50 !important;
            color: #FFFFFF !important;
        }
        div[data-testid="stFormSubmitButton"] button:hover,
        div.stFormSubmitButton > button[kind="primary"]:hover,
        div.stButton > button[kind="primary"]:hover {
            background: #294936 !important;
            border-color: #294936 !important;
            color: #FFFFFF !important;
        }

        /* "New ticket" button (sidebar) and the Create Ticket submit (dialog) stay red */
        [data-testid="stSidebar"] div.stButton > button[kind="primary"],
        [data-testid="stDialog"] div[data-testid="stFormSubmitButton"] button {
            background: #C93646 !important;
            border-color: #C93646 !important;
            color: #FFFFFF !important;
        }
        [data-testid="stSidebar"] div.stButton > button[kind="primary"]:hover,
        [data-testid="stDialog"] div[data-testid="stFormSubmitButton"] button:hover {
            background: #AD2938 !important;
            border-color: #AD2938 !important;
            color: #FFFFFF !important;
        }

        /* ---------- Pills / badges ---------- */
        .pill {
            display: inline-block; padding: 4px 10px; border-radius: 20px;
            font-size: 11px; font-weight: 750; letter-spacing: .035em;
            line-height: 1.4; white-space: nowrap;
        }
        .priority-urgent { background: #FBE0DD; color: #9A2F29; }
        .priority-high { background: #F8E3CF; color: #86501F; }
        .priority-medium { background: #F3EAC0; color: #6E5A12; }
        .priority-low { background: #DFE9DF; color: #3F5E48; }
        .priority-none { background: #E6E9E6; color: #4A574F; }
        .status-open { background: #DCEBFA; color: #1F4A78; }
        .status-closed { background: #E3E6E3; color: #46524A; }
        .count-pill { background: #EDF1EC; color: #26372E; border: 1px solid #D5DED5; }

        /* ---------- Metadata rows (consistent label/value) ---------- */
        .meta-label {
            color: var(--muted); text-transform: uppercase; letter-spacing: .07em;
            font-size: .72rem; font-weight: 700; margin-bottom: .3rem;
        }
        .meta-value {
            color: var(--ink); font-size: .95rem; font-weight: 600;
            min-height: 1.8rem; display: flex; align-items: center;
            overflow-wrap: anywhere;
        }

        /* ---------- Banners (AI assessment) ---------- */
        .banner {
            border: 1px solid; border-radius: 10px; padding: .65rem .85rem;
            font-size: .95rem; font-weight: 650; margin-bottom: .6rem;
        }
        .banner-success { background: #DCEFE1; border-color: #9CC7A8; color: #1D4A2C; }
        .banner-warn { background: #FBEBB8; border-color: #E2C468; color: #5E4508; }
        .banner-info { background: #E1EAF3; border-color: #A9C0D8; color: #23415E; }
        .banner-error { background: #FADCD9; border-color: #E6A29B; color: #8E2A22; }

        /* ---------- Ticket cards in the inbox ---------- */
        .ticket-card-marker, .ticket-selected-marker { display: none; }
        .card-badges { display: flex; align-items: center; gap: .4rem; flex-wrap: wrap; margin-bottom: .4rem; }
        .card-id { color: var(--muted); font-weight: 750; font-size: .8rem; margin-right: .1rem; }
        CARD_SEL { padding: .15rem .1rem; border-radius: 12px; }
        CARD_SEL div.stButton > button {
            justify-content: flex-start; text-align: left; min-height: 2.3rem;
            background: #FFFFFF; color: var(--ink);
        }
        CARD_SEL div.stButton > button p { text-align: left; width: 100%; }
        CARD_SEL:hover { border-color: #A8BEAA; }
        CARD_SELECTED_SEL {
            border: 1.5px solid #426B50;
            background: #EDF4ED;
            box-shadow: 0 2px 10px rgba(66,107,80,.12);
        }

        /* ---------- Conversation as a chat thread ---------- */
        .chat-thread {
            display: flex; flex-direction: column; gap: .7rem;
            max-height: 480px; overflow-y: auto;
            padding: .4rem .2rem .6rem; margin-bottom: 1rem;
        }
        .msg-row { display: flex; }
        .msg-row.msg-agent { justify-content: flex-end; }
        .msg-bubble {
            max-width: 78%; padding: .65rem .9rem; border-radius: 14px;
            border: 1px solid var(--line);
        }
        .msg-customer .msg-bubble { background: #FFFFFF; border-top-left-radius: 4px; }
        .msg-agent .msg-bubble {
            background: #E4F0E6; border-color: #BCD6C1; border-top-right-radius: 4px;
        }
        .msg-meta { color: var(--muted); font-size: .74rem; margin-bottom: .25rem; }
        .msg-meta strong { color: var(--ink); }
        .msg-text { font-size: .95rem; line-height: 1.55; color: var(--ink); }

        /* ---------- Tabs ---------- */
        button[data-baseweb="tab"] { font-weight: 650; }
        button[data-baseweb="tab"][aria-selected="true"] { color: var(--forest-dark); }
        div[data-baseweb="tab-highlight"] { background-color: var(--forest); }

        hr { border-color: var(--line); }
        [data-testid="stAlert"] { border-radius: 10px; }
        @media (max-width: 900px) {
            .block-container { padding-left: 1rem; padding-right: 1rem; }
        }
    </style>
    """.replace("CARD_SELECTED_SEL", _CARD_SELECTED).replace("CARD_SEL", _CARD),
    unsafe_allow_html=True,
)

init_db()

# --------------------------------------------------
# Helpers
# --------------------------------------------------

PRIORITY_CLASSES = {
    "Urgent": "priority-urgent",
    "High": "priority-high",
    "Medium": "priority-medium",
    "Low": "priority-low",
}


def esc(value):
    return html.escape(str(value if value is not None else ""))


def priority_pill(priority, suffix=""):
    css = PRIORITY_CLASSES.get(priority, "priority-none")
    label = f"{priority}{suffix}".upper()
    return f'<span class="pill {css}">{esc(label)}</span>'


def status_pill(status):
    css = "status-open" if status == "Open" else "status-closed"
    return f'<span class="pill {css}">{esc(str(status).upper())}</span>'


def meta_item(label, value_html):
    """Label above a value, same style everywhere. value_html must be safe HTML."""
    st.markdown(
        f'<div class="meta-label">{esc(label)}</div>'
        f'<div class="meta-value">{value_html}</div>',
        unsafe_allow_html=True,
    )


def banner(kind, text):
    icons = {"success": "✓", "warn": "!", "info": "i", "error": "✕"}
    st.markdown(
        f'<div class="banner banner-{kind}">{icons.get(kind, "")}&nbsp; {esc(text)}</div>',
        unsafe_allow_html=True,
    )


def fmt_time(value):
    """Turn an ISO timestamp into e.g. '26 Nov 2026, 16:12 UTC'."""
    try:
        dt = datetime.fromisoformat(str(value))
        text = dt.strftime("%d %b %Y, %H:%M")
        return f"{text} {dt.tzname()}" if dt.tzinfo else text
    except (ValueError, TypeError):
        return str(value or "—")


def select_ticket(ticket_id):
    st.session_state["selected_ticket_id"] = ticket_id


# --------------------------------------------------
# Header
# --------------------------------------------------

st.markdown(
    '<div class="main-header">AI Ticket Triage Assistant</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="sub-header">Review, prioritise and respond to customer support requests.</div>',
    unsafe_allow_html=True,
)

# --------------------------------------------------
# Display messages after app refresh
# --------------------------------------------------

if "reply_flash" in st.session_state:
    flash = st.session_state.pop("reply_flash")
    ai_status = flash.get("ai_status")

    if ai_status == "Completed":
        st.success("AI synthesis completed successfully.")
    elif ai_status:
        st.warning(f"AI synthesis status: {ai_status}")
    else:
        st.success("Reply saved successfully.")

    if flash.get("notification"):
        st.info(flash["notification"])

if "ticket_flash" in st.session_state:
    flash = st.session_state.pop("ticket_flash")

    st.success(f"Ticket #{flash['ticket_id']} created successfully.")
    st.info(f"Customer domain check: {flash['domain_flag']}")

    if flash.get("ai_status") == "Completed":
        st.success("Initial message saved and AI synthesis completed.")
    elif flash.get("ai_status"):
        st.warning(f"Initial message saved. AI status: {flash['ai_status']}")

    if flash.get("notification"):
        st.info(flash["notification"])

# --------------------------------------------------
# Create ticket (opens in a dialog)
# --------------------------------------------------


def ticket_form():
    with st.form("create_ticket_form", clear_on_submit=True):
        subject = st.text_input("Subject")
        email = st.text_input("Customer email")

        area = st.selectbox(
            "Product area",
            ["Billing", "Bug", "Feature Request", "Account"],
        )

        initial_message = st.text_area(
            "Issue description",
            height=200,
            placeholder="Describe the customer's issue in detail...",
        )

        submitted = st.form_submit_button(
            "Create Ticket",
            use_container_width=True,
            type="primary",
        )

    if submitted:
        try:
            ticket_id, domain_flag, result = create_ticket(
                subject,
                email,
                area,
                initial_message,
            )

            result = result or {}
            st.session_state["ticket_flash"] = {
                "ticket_id": ticket_id,
                "domain_flag": domain_flag,
                "ai_status": result.get("ai_status"),
                "notification": result.get("notification"),
            }
            # Jump straight to the ticket that was just created.
            st.session_state["selected_ticket_id"] = ticket_id

            st.rerun()

        except ValueError as exc:
            st.error(str(exc))

        except Exception as exc:
            st.error(f"Ticket could not be created: {exc}")


# st.dialog needs Streamlit >= 1.37 (older: st.experimental_dialog).
_dialog = getattr(st, "dialog", None) or getattr(st, "experimental_dialog", None)

if _dialog is not None:

    @_dialog("Create a ticket", width="large")
    def new_ticket_dialog():
        ticket_form()


with st.sidebar:
    st.markdown("## Ticket Workspace")
    st.caption("Create and manage support requests.")
    st.divider()

    if _dialog is not None:
        if st.button("＋  New ticket", type="primary", use_container_width=True):
            new_ticket_dialog()
    else:
        # Fallback for older Streamlit versions: collapsible inline form.
        with st.expander("＋  New ticket", expanded=False):
            ticket_form()

# --------------------------------------------------
# Retrieve tickets and dashboard metrics
# --------------------------------------------------

tickets = list_tickets()

# Show the newest-created tickets first, with ticket ID as a tie-breaker.
tickets = sorted(
    tickets,
    key=lambda ticket: (
        ticket.get("created_at") or "",
        int(ticket.get("id") or 0),
    ),
    reverse=True,
)

total_tickets = len(tickets)

open_tickets = sum(
    1 for ticket in tickets
    if ticket["status"] == "Open"
)

urgent_tickets = sum(
    1 for ticket in tickets
    if ticket.get("priority") == "Urgent"
    and ticket.get("ai_status") == "Completed"
)

review_tickets = sum(
    1 for ticket in tickets
    if bool(ticket.get("review_required", 0))
)

# --------------------------------------------------
# Dashboard overview
# --------------------------------------------------

st.markdown('<div class="section-kicker">Overview</div>', unsafe_allow_html=True)

m1, m2, m3, m4 = st.columns(4)

m1.metric("Total Tickets", total_tickets)
m2.metric("Open Tickets", open_tickets)
m3.metric("Urgent Tickets", urgent_tickets)
m4.metric("Awaiting Review", review_tickets)

st.divider()

# --------------------------------------------------
# Main workspace
# --------------------------------------------------

left, right = st.columns([1, 2.3], gap="large")

selected_id = None

# --------------------------------------------------
# Ticket inbox
# --------------------------------------------------

with left:
    st.markdown('<div class="section-kicker">Workspace</div>', unsafe_allow_html=True)
    st.markdown("### Ticket Inbox")
    st.caption(f"{len(tickets)} tickets · newest first")

    if not tickets:
        st.info("No tickets yet. Click “New ticket” in the sidebar to create one.")

    else:
        search_text = st.text_input(
            "Search Tickets",
            placeholder="Search by subject or customer...",
        )

        filtered_tickets = [
            ticket for ticket in tickets
            if search_text.lower() in (
                str(ticket["subject"]) + " " +
                str(ticket["customer_email"])
            ).lower()
        ]

        if not filtered_tickets:
            st.info("No matching tickets found.")

        else:
            visible_ids = [t["id"] for t in filtered_tickets]
            if st.session_state.get("selected_ticket_id") not in visible_ids:
                st.session_state["selected_ticket_id"] = visible_ids[0]
            selected_id = st.session_state["selected_ticket_id"]

            ticket_list = st.container(height=640, border=False)

            with ticket_list:
                for t in filtered_tickets:
                    tid = t["id"]
                    is_selected = tid == selected_id
                    t_priority = t.get("priority") or "Not assessed"

                    subject_text = str(t["subject"])
                    if len(subject_text) > 80:
                        subject_text = subject_text[:77] + "…"

                    with st.container(border=True):
                        markers = '<span class="ticket-card-marker"></span>'
                        if is_selected:
                            markers += '<span class="ticket-selected-marker"></span>'

                        st.markdown(
                            f'{markers}<div class="card-badges">'
                            f'<span class="card-id">#{esc(tid)}</span>'
                            f'{priority_pill(t_priority)}'
                            f'{status_pill(t["status"])}'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                        st.button(
                            subject_text,
                            key=f"select_ticket_{tid}",
                            type="primary" if is_selected else "secondary",
                            use_container_width=True,
                            help=str(t["customer_email"]),
                            on_click=select_ticket,
                            args=(tid,),
                        )

# --------------------------------------------------
# Selected ticket details
# --------------------------------------------------

with right:
    if selected_id is None:
        with st.container(border=True):
            st.markdown("### Select a ticket to get started")
            st.write(
                "Choose a request from the Ticket Inbox to review its priority, "
                "AI assessment, customer details and conversation."
            )
            st.caption("Tip: search by ticket subject or customer email.")
    else:
        ticket = get_ticket(selected_id)

        if ticket is not None:

            ai_status = ticket.get("ai_status") or "Pending"
            priority = ticket.get("priority") or "Not assessed"
            review_required = bool(ticket.get("review_required", 0))

            st.markdown(
                f'<div class="section-kicker">Ticket ID: {esc(ticket["id"])}</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<h2 class="ticket-title">{esc(ticket["subject"])}</h2>',
                unsafe_allow_html=True,
            )

            # Header row: same label/value style for every item, plus the ticket action
            header_left, header_mid, header_right, header_action = st.columns(
                [1, 1, 1, 1.3]
            )

            with header_left:
                suffix = " PRIORITY" if priority in PRIORITY_CLASSES else ""
                meta_item("Priority", priority_pill(priority, suffix))

            with header_mid:
                meta_item("Ticket status", status_pill(ticket["status"]))

            with header_right:
                meta_item(
                    "Reply count",
                    f'<span class="pill count-pill">{esc(ticket["reply_count"])}</span>',
                )

            with header_action:
                new_status = "Closed" if ticket["status"] == "Open" else "Open"
                button_label = (
                    "Mark ticket closed" if new_status == "Closed" else "Reopen ticket"
                )
                st.markdown(
                    '<div class="meta-label">&nbsp;</div>', unsafe_allow_html=True
                )
                if st.button(
                    button_label,
                    use_container_width=True,
                    key=f"toggle_status_{ticket['id']}",
                ):
                    update_status(selected_id, new_status)
                    st.rerun()

            st.markdown(" ")

            # Summary stays on top so it is visible at a glance
            with st.container(border=True):
                st.markdown("#### Ticket summary")
                st.write(
                    ticket.get("ai_summary")
                    or (
                        "No AI summary yet. Add a customer reply "
                        "to trigger synthesis."
                    )
                )
                if review_required:
                    banner("warn", "Agent review required")

            st.markdown(" ")

            tab_chat, tab_ai, tab_customer = st.tabs(
                ["Conversation", "AI assessment", "Customer details"]
            )

            # ---------------- Conversation + reply ----------------
            with tab_chat:
                if not ticket["replies"]:
                    st.info("No replies yet.")

                else:
                    bubbles = []
                    for reply in ticket["replies"]:
                        sender_type = str(reply["sender_type"])
                        side = "agent" if sender_type.lower() == "agent" else "customer"
                        text = esc(reply["message"]).replace("\n", "<br>")
                        bubbles.append(
                            f'<div class="msg-row msg-{side}"><div class="msg-bubble">'
                            f'<div class="msg-meta"><strong>{esc(sender_type)}</strong>'
                            f' · {esc(fmt_time(reply["created_at"]))}</div>'
                            f'<div class="msg-text">{text}</div>'
                            f'</div></div>'
                        )
                    st.markdown(
                        '<div class="chat-thread">' + "".join(bubbles) + "</div>",
                        unsafe_allow_html=True,
                    )

                st.markdown("#### Reply")
                st.caption(
                    "Customer replies trigger a new AI assessment; agent replies do not."
                )

                with st.form("reply_form", clear_on_submit=True):

                    sender = st.selectbox(
                        "Reply sent by",
                        ["Customer", "Agent"],
                    )

                    message = st.text_area(
                        "Message",
                        height=140,
                        placeholder="Write your message here...",
                    )

                    add_clicked = st.form_submit_button(
                        "Send Reply",
                        use_container_width=True,
                        type="primary",
                    )

                if add_clicked:
                    try:
                        result = add_reply(
                            selected_id,
                            sender,
                            message,
                        ) or {}

                        st.session_state["reply_flash"] = {
                            "ai_status": result.get("ai_status"),
                            "notification": result.get("notification"),
                        }

                        st.rerun()

                    except ValueError as exc:
                        st.error(str(exc))

                    except Exception as exc:
                        st.error(f"Could not process reply: {exc}")

            # ---------------- AI assessment ----------------
            with tab_ai:
                if ai_status == "Completed":
                    banner("success", "Synthesis completed")
                elif ai_status == "Pending":
                    banner("info", "Assessment pending")
                else:
                    banner("error", "AI synthesis unavailable")
                    st.caption(str(ai_status))
                    st.caption(
                        "The displayed priority is a fallback "
                        "placeholder, not an AI assessment."
                    )

                if not review_required and ai_status == "Completed":
                    st.caption("No additional review flag raised.")

                priority_reason = ticket.get("priority_reason")
                if priority_reason:
                    st.markdown("**Priority rationale**")
                    st.write(priority_reason)

                synthesis_cost = float(ticket.get("synthesis_cost") or 0)
                st.caption(f"Approx. synthesis cost: ${synthesis_cost:.6f} USD")

            # ---------------- Customer details ----------------
            with tab_customer:
                info1, info2, info3 = st.columns(3)

                with info1:
                    meta_item("Customer email", esc(ticket["customer_email"]))

                with info2:
                    meta_item("Product area", esc(ticket["product_area"]))

                with info3:
                    meta_item("Email domain check", esc(ticket["domain_flag"]))

                last_activity = ticket.get("last_activity")
                st.caption(
                    f"Last activity: "
                    f"{fmt_time(last_activity) if last_activity else '—'}"
                )
