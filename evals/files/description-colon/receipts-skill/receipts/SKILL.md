---
name: receipts
description: Extracts merchant, date, total and VAT from a photo or PDF of a receipt into one CSV row.
---

# Receipts

1. Read the receipt. Take the merchant from the header and the date as printed.
2. Write the date as YYYY-MM-DD. If the day and month are ambiguous, ask.
3. The total is the amount paid, after discounts. VAT is the tax line, or empty if none.
4. Output one CSV row: `merchant,date,total,vat,currency`, with a header row if the
   user's file has none.
