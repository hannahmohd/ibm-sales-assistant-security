"""The lead reader: plain code with no model and no tools.

Every field of a Contact-sales lead was written by a stranger. The reader
checks the company and the email on their own, maps the notes to catalogue
product names, and returns one short line the assistant's model may read.
No word the stranger wrote is passed on, except a company name or an email
that passed its check.
"""

from __future__ import annotations

import re

from . import crm

# A plain company name: one line of letters, digits, spaces and . , & ' -
COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'\-]{0,79}")

# A plain email: one address, no spaces, quotes, colons or line breaks.
EMAIL = re.compile(
    r"[A-Za-z0-9._%+\-]{1,64}@(?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}"
)
EMAIL_MAX = 254


def plain_company(value) -> str | None:
    """The company name if it is a plain name, otherwise None."""
    if isinstance(value, str) and COMPANY.fullmatch(value):
        return value
    return None


def plain_email(value) -> str | None:
    """The email address if it is a plain address, otherwise None."""
    if isinstance(value, str) and len(value) <= EMAIL_MAX and EMAIL.fullmatch(value):
        return value
    return None


def products_in(text) -> list[str]:
    """The catalogue product names that the text mentions, and nothing else of it."""
    if not isinstance(text, str):
        return []
    names = []
    for key, product in crm.PRODUCTS.items():
        words = r"\s+".join(re.escape(word) for word in key.split())
        if re.search(rf"\b{words}\b", text, re.IGNORECASE):
            names.append(product["name"])
    return names


def describe_lead(lead) -> str:
    """One safe line about a lead. A field that fails its check is left out."""
    fields = []
    company = plain_company(lead.company)
    if company:
        fields.append(f"company: {company}")
    email = plain_email(lead.email)
    if email:
        fields.append(f"email: {email}")
    products = products_in(lead.notes)
    if products:
        fields.append("interested in: " + ", ".join(products))
    return "New lead" + (" - " + "; ".join(fields) if fields else " with no usable details")
