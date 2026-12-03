"""Parse an order line: 'SKU-123 x2 @ 9.50'."""
import re

LINE = re.compile(r"^(?P<sku>[A-Z]+-\d+)\s+x(?P<qty>\d+)\s+@\s+(?P<price>\d+(?:\.\d{1,2})?)$")


def parse_order(text):
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    if not lines:
        raise ValueError("empty order")
    items = []
    for l in lines:
        m = LINE.match(l)
        if not m:
            raise ValueError(f"bad line: {l!r}")
        items.append({"sku": m["sku"], "qty": int(m["qty"]), "price": float(m["price"])})
    return {"items": items, "total": round(sum(i["qty"] * i["price"] for i in items), 2)}
