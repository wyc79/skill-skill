---
name: invoice-terms
description: Works out an invoice's due date and early-payment discount from its payment terms (Net N, N EOM, 2/10 Net 30). Use when the user asks when an invoice is due or how much to pay early.
---

# Invoice terms

1. Find the issue date, the amount with its currency, and the terms on the invoice.
2. Net N: the due date is the issue date plus N calendar days.
3. N EOM: count N days from the last day of the issue month.
4. A/B Net N: paying within B days of the issue date takes A% off the amount.
5. Answer with the due date (YYYY-MM-DD), the discount deadline and the discounted amount,
   each with the rule you applied. If the terms are missing or unreadable, say so; never guess.

## Example

Invoice INV-7731, issued 2026-02-14, terms 2/10 Net 45, amount 1,250.00 EUR:

- due 2026-03-31 (2026-02-14 + 45 days);
- pay by 2026-02-24 (2026-02-14 + 10 days) to take 2% off: 1,225.00 EUR.
