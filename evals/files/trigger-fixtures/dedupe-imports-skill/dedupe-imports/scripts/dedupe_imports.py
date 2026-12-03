"""Remove exact-duplicate import lines and merge repeated `from m import a` lines."""
import argparse
import re
import sys
from pathlib import Path

FROM = re.compile(r"^from\s+(\S+)\s+import\s+(.+)$")


def dedupe(text):
    seen, merged, out = set(), {}, []
    for line in text.splitlines():
        m = FROM.match(line)
        if m and "(" not in line:
            names = [n.strip() for n in m.group(2).split(",")]
            if m.group(1) in merged:
                merged[m.group(1)].extend(n for n in names if n not in merged[m.group(1)])
                continue
            merged[m.group(1)] = names
            out.append(("from", m.group(1)))
            continue
        if line.startswith("import ") and line in seen:
            continue
        seen.add(line)
        out.append(("line", line))
    lines = [f"from {v} import {', '.join(merged[v])}" if k == "from" else v for k, v in out]
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    root = Path(args.path)
    changed = 0
    for f in [root] if root.is_file() else sorted(root.rglob("*.py")):
        old = f.read_text(encoding="utf-8")
        new = dedupe(old)
        if new != old:
            changed += 1
            print(f"would change: {f}" if args.check else f"changed: {f}")
            if not args.check:
                f.write_text(new, encoding="utf-8")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
