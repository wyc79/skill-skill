def total(lines):
  return sum(l["qty"] * l["price"] for l in lines)


def apply_discount(amount, pct):
  if pct < 0 or pct > 100:
    raise ValueError("pct must be within 0-100")
  return amount * (1 - pct / 100)
