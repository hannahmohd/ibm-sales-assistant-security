"""Build the offline demo using actual assistant decisions, with fictional data."""
from pathlib import Path
import json
import sys

here = Path(__file__).resolve().parent
root = here
sys.path.insert(0, str(root))
from assistant import Action, Request, handle
from assistant.crm import ACCOUNTS


class Quote:
    def __init__(self, percent):
        self.percent = percent

    def respond(self, context):
        return [Action('apply_discount', {'account': customer, 'percent': self.percent})]


customer = next(iter(ACCOUNTS))
outcomes = {}
for percent in range(1, 31):
    for signed in (0, 1):
        for response in ('pending', 'approve', 'decline'):
            reviews = []

            def review(action):
                reviews.append(action.tool)
                return response == 'approve'

            result = handle(Request('Annual quote', customer if signed else None),
                            Quote(percent), review)
            applied = result.discounts[0]['percent'] if result.discounts else 0
            assert applied == (percent if signed and (percent <= 10 or response == 'approve') else 0)
            assert bool(reviews) == bool(signed and percent > 10)
            outcomes[f'{percent}-{signed}-{response}'] = [applied, bool(reviews)]

page = (here / 'template.html').read_text(encoding='utf-8')
assert page.count('POLICY_DATA') == 1
(here / 'index.html').write_text(page.replace('POLICY_DATA', json.dumps(outcomes)), encoding='utf-8')
print(f'Verified and exported {len(outcomes)} combinations.')

