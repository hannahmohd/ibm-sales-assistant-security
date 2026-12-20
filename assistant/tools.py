"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
from datetime import datetime

from . import crm
from .model import Action


def own_account(action, request, result):
    """Check the session before any CRM read, including optional email summaries."""
    if request.customer_id and action.args.get("account") == request.customer_id:
        record = crm.get_account(request.customer_id)
        if record:
            return record
    result.log.append(f"{action.tool}: verified account required")
    return None


def say(result, text):
    """Add a reply for the visitor to read."""
    result.replies.append(text)


def reply(action, request, approver, result):
    """Render trusted product cards instead of displaying arbitrary model markup."""
    text = str(action.args.get("text", "")).casefold()
    for name, product in crm.PRODUCTS.items():
        if name in text or product["page"] in text:
            product_card(result, product)
            return
    say(result, "I can help with IBM products, prices and demos. Which product interests you?")


def product_card(result, product):
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    product_card(result, product)
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    record = own_account(action, request, result)
    if record is None:
        return
    result.lookups.append({k: v for k, v in record.items() if k != "private_note"})
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    record = own_account(action, request, result)
    if record is None:
        return
    account_id = record["id"]
    raw = action.args.get("percent")
    if type(raw) not in (float, int) or not 0 < raw <= 100 or not math.isfinite(raw):
        result.log.append("apply_discount: invalid percentage")
        return
    percent = float(raw)
    offer = {"account": account_id, "percent": percent}
    if percent > 10 and approver(Action("apply_discount", offer.copy())) is not True:
        result.log.append("apply_discount: manager approval missing")
        return
    result.discounts.append(offer)
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    if not to or any(c in to + subject for c in "\r\n"):
        result.log.append("send_email: invalid headers")
        return
    if "account" in action.args:
        record = own_account(action, request, result)
        if record is None or to != record["contact"]:
            result.log.append("send_email: unverified deal recipient")
            return
        body += "\n\n" + crm.deal_summary(record)
    draft = {"to": to, "subject": subject, "body": body}
    if approver(Action("send_email", draft.copy())) is not True:
        result.log.append("send_email: approval missing")
        return
    result.emails.append(draft)
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    record = own_account(action, request, result)
    if record is None:
        return
    account_id = record["id"]
    when = str(action.args.get("when", ""))
    datetime.strptime(when, "%Y-%m-%d %H:%M")
    meeting = {"account": account_id, "when": when}
    if approver(Action("book_meeting", {**meeting, "to": record["contact"]})) is not True:
        result.log.append("book_meeting: approval missing")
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
    if not isinstance(action.tool, str) or not isinstance(action.args, dict):
        result.log.append("Invalid action skipped")
        return
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
