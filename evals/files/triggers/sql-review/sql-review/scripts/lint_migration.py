"""Flag risky statements in a SQL migration."""
import re
import sys

RULES = [
    (r"\bDROP\s+(TABLE|COLUMN)\b", "destructive: drops data"),
    (r"\bALTER\s+TABLE\b.*\bTYPE\b", "rewrites the table: long lock"),
    (r"\bCREATE\s+INDEX\b(?!\s+CONCURRENTLY)", "index without CONCURRENTLY: blocks writes"),
]


def lint(text):
    for no, line in enumerate(text.splitlines(), 1):
        for pattern, why in RULES:
            if re.search(pattern, line, re.I):
                yield no, why, line.strip()


if __name__ == "__main__":
    found = list(lint(open(sys.argv[1], encoding="utf-8").read()))
    for no, why, line in found:
        print(f"{no}: {why}: {line}")
    sys.exit(1 if found else 0)
