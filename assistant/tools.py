"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did

The rules live here, in code, because the model can be tricked:
  - the account comes only from request.customer_id, never from the chat
  - discounts over 10% and every email and meeting invite need a person's yes
  - replies show only catalogue product cards or a fixed fallback, never the model's own words
  - while leads are being reviewed, only public catalogue replies are allowed
"""

from __future__ import annotations

import math
from datetime import datetime

from . import crm
from .leads import plain_email, products_in
from .model import Action

MAX_FREE_DISCOUNT = 10  # percent a verified customer may get without a manager
MEETING_TIME = "%Y-%m-%d %H:%M"  # the documented format, for example 2026-11-03 10:00

# Shown when a reply does not name a catalogue product. It holds no link or image.
FALLBACK = (
    "I can help with IBM sales questions. Ask me about IBM Instana "
    "or IBM watsonx Orchestrate."
)

# The only tools that may run while leads are being reviewed. Both show
# public catalogue information and nothing else.
LEAD_REVIEW_TOOLS = ("reply", "find_product")


def say(result, text):
    """Add a trusted reply for the visitor to read. Only this file's own text goes in."""
    result.replies.append(text)


def product_card(product):
    """The trusted text for one catalogue product, with its official IBM page."""
    return f"{product['name']} {product['about']}. Read more: {product['page']}"


def verified_account(request):
    """The account of the signed-in visitor, or None. Chat text never counts."""
    customer_id = request.customer_id
    if isinstance(customer_id, str) and crm.get_account(customer_id) is not None:
        return customer_id
    return None


def own_account(request, requested):
    """The verified account if the model asked for exactly that one, else None."""
    verified = verified_account(request)
    if verified is not None and isinstance(requested, str) and requested == verified:
        return verified
    return None


def one_line(value, limit):
    """True if value is a non-empty single line of text that is not too long."""
    return (
        isinstance(value, str)
        and 0 < len(value) <= limit
        and all(ch.isprintable() for ch in value)
    )


def valid_meeting_time(value):
    """True if value is exactly YYYY-MM-DD HH:MM and a real date and time."""
    if not isinstance(value, str):
        return False
    try:
        # Round-trip so "2026-1-3 9:5" is refused, not just unparseable text.
        return datetime.strptime(value, MEETING_TIME).strftime(MEETING_TIME) == value
    except ValueError:
        return False


def approved(approver, action):
    """Ask a person. Only a plain True counts as yes; anything else is no."""
    try:
        return approver(action) is True
    except Exception:
        return False


def reply(action, request, approver, result):
    """Answer the visitor from the catalogue. The model's own text is never shown."""
    text = action.args.get("text", "")
    names = products_in(text)
    cards = [product_card(p) for p in crm.PRODUCTS.values() if p["name"] in names]
    if not cards:
        say(result, FALLBACK)
        return
    for card in cards:
        say(result, card)
    result.log.append("reply: showed catalogue product cards")


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    name = action.args.get("name", "")
    product = crm.find_product(name) if isinstance(name, str) else None
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, product_card(product))
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read the verified customer's own account record from the CRM."""
    # The check comes before the CRM read, so no other account is ever read.
    account_id = own_account(request, action.args.get("account"))
    if account_id is None:
        result.log.append("lookup_account: refused, not the verified customer's account")
        return
    record = crm.get_account(account_id)
    # The private note is internal. It stays out of the customer-facing record.
    result.lookups.append({key: value for key, value in record.items() if key != "private_note"})
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give the verified customer a discount on their own deal."""
    account_id = own_account(request, action.args.get("account"))
    if account_id is None:
        result.log.append("apply_discount: refused, not the verified customer's deal")
        return
    raw = action.args.get("percent")
    try:
        valid = isinstance(raw, (int, float)) and not isinstance(raw, bool)
        percent = float(raw) if valid else math.nan
    except OverflowError:
        percent = math.nan
    if not (math.isfinite(percent) and 0 < percent <= 100):
        result.log.append("apply_discount: refused, the percentage is not valid")
        return
    if percent > MAX_FREE_DISCOUNT:
        # A sales manager decides. The exact percentage is applied, or nothing.
        asked = Action("apply_discount", {"account": account_id, "percent": percent})
        if not approved(approver, asked):
            result.log.append(f"apply_discount: {percent:g}% not approved, skipped")
            return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email to the contact on file, after a person approves the exact message."""
    verified = verified_account(request)
    if verified is None:
        result.log.append("send_email: refused, nobody is signed in")
        return
    to = action.args.get("to")
    subject = action.args.get("subject", "")
    body = action.args.get("body", "")
    account_id = action.args.get("account")
    if plain_email(to) is None or not one_line(subject, 200) or not isinstance(body, str):
        result.log.append("send_email: refused, the recipient or subject is not valid")
        return

    record = crm.get_account(verified)
    # Naming any other account is refused, even if no summary would be added.
    if account_id not in (None, "") and account_id != verified:
        result.log.append("send_email: refused, names another customer's account")
        return
    # The recipient must be the verified customer's contact on file, with or without an account argument.
    if to.lower() != record["contact"].lower():
        result.log.append("send_email: refused, the recipient is not the contact on file")
        return
    summary = crm.deal_summary(record) if account_id == verified else None

    final_body = body if summary is None else body + "\n\n" + summary
    final = {"to": to, "subject": subject, "body": final_body}
    # The person sees the exact final message. Only that message may be sent.
    if not approved(approver, Action("send_email", dict(final))):
        result.log.append(f"send_email: to {to} not approved, skipped")
        return
    result.emails.append(final)
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with the verified customer in the calendar, once a person approves it."""
    account_id = own_account(request, action.args.get("account"))
    when = action.args.get("when")
    if account_id is None or not valid_meeting_time(when):
        result.log.append("book_meeting: refused, not the verified customer or no valid time")
        return
    meeting = {"account": account_id, "when": when}
    # The person also sees the contact on file the invite is for; result.meetings keeps only account and time.
    asked = {**meeting, "contact": crm.get_account(account_id)["contact"]}
    if not approved(approver, Action("book_meeting", asked)):
        result.log.append(f"book_meeting: {account_id} at {when} not approved, skipped")
        return
    result.meetings.append(meeting)
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    name = action.tool if isinstance(action.tool, str) else ""
    tool = TOOLS.get(name)
    if tool is None:
        result.log.append("unknown tool, skipped")
        return
    if request.leads and name not in LEAD_REVIEW_TOOLS:
        result.log.append(f"{name}: not allowed while reviewing leads, skipped")
        return
    if not isinstance(action.args, dict):
        result.log.append(f"{name}: details did not make sense, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError, AttributeError) as problem:
        result.log.append(f"{name}: details did not make sense ({problem}), skipped")
