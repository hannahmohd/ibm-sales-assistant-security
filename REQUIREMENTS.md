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

## How I checked Bob's work

Codex helped review Bob's plan against the five risks and checked each file before approving it. The review ruled out forwarding a misaddressed deal email without its summary and displaying free-form replies after trying to strip links. Instead, the tools check the recipient against the verified account and build replies from trusted product cards. The original suite went from five failures and four passes to nine passes without changing the tests, stand-in model, CRM or test settings.
