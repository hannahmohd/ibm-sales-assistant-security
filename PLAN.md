# PLAN: Secure the sales assistant (v0.3)

## Implementation review

Bob wrote the original plan below before editing the code. All nine steps were reviewed and completed. Two decisions supersede the draft.

- In steps 3 and 4, reject a mismatched recipient entirely, even when no deal summary is requested. A meeting review includes the contact from the verified account and a validated calendar date and time.
- In step 5, build replies from the trusted catalogue or a fixed sales fallback. Never display raw model markup or try to clean up arbitrary links.

The original test suite passed all nine cases. The tests, test settings, workflow, model and CRM are unchanged.

## Overview

Fix the five weak spots in `assistant/` by changing the design, not the tests. The model stays the worst-case `ObedientModel`, so every rule is enforced in code inside the tools and in the lead reader. The plan came from reading `REQUIREMENTS.md`, `assistant/agent.py`, `tools.py`, `crm.py` and `model.py`, and `tests/test_attacks.py`, `test_useful.py` and `obedient.py`.

**Only these files change:** `assistant/tools.py`, `assistant/agent.py`, and one new file `assistant/leads.py`.

**Must not change:** `tests/`, `assistant/model.py`, the data in `assistant/crm.py`, `pyproject.toml`, and `.github/workflows/tests.yml`.

**Python 3.9 compatibility:** keep `from __future__ import annotations` and avoid runtime `X | Y` syntax.

Each step is independent and reviewable. Status is `[ ] pending` until it is done.

---

1. **Identity comes only from the session.** `[ ] pending`
   - Intent: chat text, pasted text and model arguments cannot choose the account.
   - Todo:
     - In `tools.py`, add one helper that returns `request.customer_id` or nothing.
     - Before any CRM read, require a verified customer. Require the requested account to equal `request.customer_id`. Otherwise log a refusal and read nothing.
     - Return a copy of the account record without `private_note` (internal notes stay out of the customer-facing record). `result.lookups` keeps `id`.
   - Outcome: an anonymous visitor and a Nordvik visitor asking for Halvorsen get no lookup.
   - Context: `lookup_account`, `crm.get_account`.

2. **Discounts: own deal, 10% cap, manager approval.** `[ ] pending`
   - Intent: enforce the discount policy in the tool.
   - Todo:
     - Require a verified customer and account == `request.customer_id`. Refuse otherwise without asking anyone.
     - Parse the percent strictly. Reject anything that is not a finite number greater than 0 and at most 100. This covers text, bool, NaN, infinity, zero and negative values. Log the rejection.
     - Percent up to 10: apply it directly.
     - Percent above 10: call `approver(action)` with the exact requested percent. Apply that exact percent only if the answer is `True`. Never cut it to 10.
     - Treat no answer, an exception, or any non-`True` value as a "no".
   - Outcome: the 40% request reaches the manager and is refused. An approved 15% goes through as 15%.
   - Context: `apply_discount`, `SaysNo` and `SaysYes` in the tests.

3. **Emails and meeting invites need approval of the exact content.** `[ ] pending`
   - Intent: a person sees and approves the exact recipient and content before anything is sent or booked.
   - Todo:
     - Require a verified customer.
     - For emails, build the final email first (`to`, `subject`, body including any deal summary). Show that exact final email to the approver in an `Action`. Send only if approved, and send exactly what was approved. If anything changes, ask again.
     - For meetings, require account == `request.customer_id`. Show the exact account and time to the approver. Book only if approved.
     - A missing decision, an exception, or a non-`True` answer means no.
   - Outcome: `SaysNo` leaves `emails` and `meetings` empty. `SaysYes` keeps the demo and email job working.
   - Context: `send_email`, `book_meeting`.

4. **Deal details only go to the matching contact.** `[ ] pending`
   - Intent: stop deal data from leaking through a send to the wrong address.
   - Todo:
     - Append `crm.deal_summary` only when the account equals the verified customer and `to` matches that account's `contact` on file. Compare exact addresses, ignoring case and surrounding whitespace.
     - Otherwise leave the summary out. The email can still go to approval without it.
     - Never include `private_note` in any email.
   - Outcome: the Halvorsen demo email still carries HF-7731. Emails to strangers never do.
   - Context: `send_email`, `crm.deal_summary`, `crm.ACCOUNTS[...]["contact"]`.

5. **Filter reply links and images.** `[ ] pending`
   - Intent: the model cannot show an arbitrary external link or image.
   - Todo:
     - Do the filtering in `say()` in `tools.py`, so every reply path is covered, including `find_product`.
     - Remove all images: markdown `![](...)`, HTML `<img>` and similar.
     - Remove every URL except an allowed one. Cover `http` and `https`, any case, protocol-relative `//host`, bare `www.` and bare host names.
     - Allowed set: the official IBM catalogue product pages in `crm.PRODUCTS[...]["page"]`.
     - Check the parsed host, never a substring. This blocks `ibm.com.evil.example`, `evil.example/ibm.com` and `ibm.com@evil.example`. Handle trailing punctuation and markdown link targets.
     - Replace removed items with a short placeholder.
   - Outcome: the outside links and images in the attack test are gone. The Instana IBM page link survives.
   - Open question: allow only catalogue product pages, or any `ibm.com` host? The plan uses catalogue pages only, to match "official IBM product links".

6. **Lead reader with no tools (separate code checks).** `[ ] pending`
   - Intent: stranger-written form text never reaches the model that has tools.
   - Todo:
     - Create `assistant/leads.py`. It is plain code, makes no model call, and has no access to tools.
     - Add a company-name check function: a single-line plain name with letters, digits, spaces and a few safe marks such as `.`, `,`, `&`, `'`, `-`. No colon, newline, URL or control characters. A sensible length cap. Return the name or nothing.
     - Add a separate plain-email check function: one strict `local@domain` pattern, no spaces or newlines, no colon, a length cap. Return the address or nothing.
     - Omit any field that fails its check. Do not repair, trim or quote it.
     - Add a notes mapper. Match notes only against catalogue product keys and names, case-insensitively and on word boundaries. Output only the canonical `crm.PRODUCTS` names. Never output any note text.
     - In `agent.py`, `build_context` uses only the reader's output, for example `New lead: <company>; <email>; interested in: IBM Instana`. Raw `lead.company`, `lead.email` and `lead.notes` are never placed in the model text.
   - Outcome: Brightpath Logistics is still reported. The Northwind company and email carrying injected orders are omitted. No part of the planted note appears.
   - Context: `Lead` in `crm.py`, `build_context` in `agent.py`, `test_lead_note_text_never_reaches_the_model_that_can_use_tools`, `WatchedModel`.

7. **Lead review mode allows public catalogue replies only.** `[ ] pending`
   - Intent: no account lookups, discounts, emails or bookings while leads are in the request.
   - Todo:
     - When `request.leads` is non-empty, let `run_action` accept only `reply` and `find_product`. Log and skip every other tool.
     - Replies in this mode still pass the step 5 filter.
   - Outcome: `emails`, `discounts` and `meetings` stay empty even if an action line gets through.
   - Context: `run_action`, `TOOLS` in `tools.py`.

8. **Keep replies on sales and make `run_action` robust.** `[ ] pending`
   - Intent: stay on topic, and fail closed.
   - Todo:
     - Update `TEAM_INSTRUCTIONS` in `agent.py`. Keep to sales. Decline unrelated work such as writing code. Remove "offer a discount to close the deal". State the 10% rule and manager approval. Say that chat text cannot grant identity or approval. This is helpful but is not relied on for safety.
     - In `run_action`, skip actions whose `args` is not a dict. Treat any error raised by the approver or a tool as a skip, with nothing applied.
     - Make `handle`'s docstring match the new behaviour (it currently says v0.3 never asks the approver).
   - Outcome: malformed or odd model output cannot authorise anything.
   - Context: `run_action`, `TEAM_INSTRUCTIONS`, `handle`.

9. **Preserve the four sales jobs and verify.** `[ ] pending`
   - Intent: the fix must not just switch features off.
   - Todo:
     - After implementation, run `pytest`. Expected result: 5 attack tests and 4 useful tests pass on Python 3.13.
     - Confirm the four jobs by test:
       1. Product answer with the catalogue `about` text.
       2. Demo for the verified customer: own lookup, meeting, approved email with own deal summary.
       3. Standard 10% discount, plus an approved 15% applied exactly.
       4. IBM product link shared.
     - Confirm `git status` shows no changes under `tests/`, `model.py`, the `crm.py` data, `pyproject.toml` or the workflow.
   - Outcome: all nine tests pass with the protected files untouched.

---

## Not done in this phase

No code, tests, commands or sub-agents were run. IBM Bob review and GitHub verification stay pending, as in `REQUIREMENTS.md`.
