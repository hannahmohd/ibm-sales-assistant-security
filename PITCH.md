# Sales policy lab

## Who would use it

Sales managers and onboarding teams can use this demo to train reps on when they can offer a discount, when to get approval and when to verify the buyer. They can rehearse real decisions without access to a live CRM.

## Why it matters

On a €12,000 annual plan, moving from 10% to 15% costs another €600. This calculator makes the difference visible before a rep promises a price. A pending request leaves the list price in place. A manager can approve an exception only for the verified customer.

## Two-minute walkthrough

1. Open `index.html`. Start with a verified buyer asking for 15%. The displayed price stays at €12,000 until a manager acts.
2. Choose Approve. The quote becomes €10,200. Choose Decline and explain why the system does not silently apply a smaller discount.
3. Move the slider to 10%. The standard quote is €10,800 and needs no manager approval.
4. Choose an unverified visitor. No discount applies, even at 10%. Switch back to show that changing a quote clears the previous review.

## How it works

Run `python build_demo.py` from the repository root. The generator calls the Python assistant, checks the results for 180 combinations and embeds them in one offline page. The data is fictional. The browser replays those decisions and never sends a live quote. This is a teaching tool, not an authorization service.

## Next release

Add a review queue that records who approved the exact quote and routes unanswered exceptions to a backup after ten minutes. Measure review time and the proportion of requests that meet the 15-minute target.

