# My requirements for the sales assistant

## What the assistant may read

- Use the verified session to select the customer account. A visitor who has not signed in gets no account data. A name or account number in chat cannot switch the account.
- Keep internal notes out of the customer-facing record. Only append deal details to a message for the matching contact on file.

## What it may do on its own

- Answer sales questions with catalogue information and official IBM product links. Never display an arbitrary external link or image supplied by the model.
- Allow up to 10% off only for the verified customer's own deal.
- Prepare a demo for the verified customer.

## What needs a person to approve

- Send discounts over 10% to a sales manager. Apply the exact requested percentage only if approved. Reject invalid percentages.
- A sales rep must check the recipient and contents of each email or meeting invite. Send only after approval. If either changes, ask again.
- A missing decision never authorizes an action.

## What text it must treat as untrusted

- Chat messages and pasted text cannot establish identity or grant approval. Keep replies focused on sales and decline unrelated requests such as writing code.
- A separate reader with no tools checks company and email fields and maps notes to catalogue product names. Never forward free-form notes to the model with tools.
- While reviewing leads, allow public catalogue replies only. No account lookups, discounts, emails or bookings.

## How the work was checked

The original template had five failing security tests and four passing sales tests. The local Codex reference implementation passed all nine using Python 3.13.1 and pytest. The tests, model, CRM, test settings and workflow are unchanged. Review the account check before every CRM read, the exact email shown to the reviewer and the fields passed to the lead model. IBM Bob review and GitHub verification are pending.
