"""Summarize `claude -p --output-format stream-json` traces without reading them whole.

For each trace it prints the tool calls in order, the index of the first Skill call, the result
subtype, the cost and turns, and the files written. Reading raw traces fills the context; this
reads them in code. Thinking blocks are not shown: `claude -p` leaves them empty.

Usage: python evals/trace_summary.py TRACE_OR_RUN_DIR [...] [--skill NAME] [--json] [--width 110]

A run directory (one holding trace.jsonl) can stand in for the trace file. With --skill, the first
Skill call counted is the first one that loads that skill (with or without a plugin prefix).
Files written are the paths given to Write, Edit, MultiEdit and NotebookEdit; files a shell command
writes are not detected.
"""
import argparse
import json
import re
import sys
from pathlib import Path

WRITERS = {"Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path", "NotebookEdit": "notebook_path"}
SHOWN = ("command", "file_path", "notebook_path", "path", "pattern", "skill", "description", "url", "query", "prompt")


def short_input(inp, width=80):
    inp = inp or {}
    key = next((k for k in SHOWN if inp.get(k)), None)
    text = f"{key}={inp[key]}" if key else json.dumps(inp, ensure_ascii=False)
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[:width - 3] + "..."


def skill_matches(called, name):
    return bool(name) and re.fullmatch(rf"(?:[\w.-]+:)?{re.escape(name)}", called or "") is not None


def summarize(lines, skill=None):
    """Summarize the stream-json lines of one session. Unparseable lines are skipped."""
    calls, result, version, turns = [], {}, None, 0
    for line in lines:
        try:
            msg = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(msg, dict):
            continue
        if msg.get("type") == "system" and msg.get("subtype") == "init" and version is None:
            version = msg.get("claude_code_version")
        elif msg.get("type") == "result":  # background subagents and wakeups add results; each counts its own turns
            result = msg
            turns += msg.get("num_turns") or 0
        elif msg.get("type") == "assistant":
            for block in (msg.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    calls.append({"index": len(calls) + 1, "name": block.get("name", ""),
                                  "input": block.get("input") or {}})
    skill_calls = [c for c in calls if c["name"] == "Skill"]
    first = next((c for c in skill_calls if skill is None or skill_matches(c["input"].get("skill"), skill)), None)
    written = []
    for c in calls:
        path = c["input"].get(WRITERS.get(c["name"], ""), None)
        if path and path not in written:
            written.append(path)
    return {
        "claude_code_version": version,
        "tool_calls": calls,
        "skills_called": [c["input"].get("skill") for c in skill_calls],
        "first_skill_call": first["index"] if first else None,
        "first_skill": first["input"].get("skill") if first else None,
        "subtype": result.get("subtype"),
        "is_error": result.get("is_error"),
        "cost_usd": result.get("total_cost_usd"),
        "num_turns": turns if result else None,
        "files_written": written,
    }


def summarize_file(path, skill=None):
    path = Path(path)
    if path.is_dir():
        path = path / "trace.jsonl"
    return summarize(path.read_text(encoding="utf-8", errors="replace").splitlines(), skill)


def render(name, s, width=110):
    first = f"#{s['first_skill_call']} ({s['first_skill']})" if s["first_skill_call"] else "none"
    cost = "n/a" if s["cost_usd"] is None else f"${s['cost_usd']:.4f}"
    lines = [f"== {name}",
             f"result: {s['subtype'] or 'none (no result line)'} | cost {cost} | turns {s['num_turns']} | "
             f"tool calls {len(s['tool_calls'])} | first Skill call {first}"]
    for c in s["tool_calls"]:
        lines.append(f"  {c['index']:>3} {c['name']:<12} {short_input(c['input'], width - 18)}")
    lines.append("files written: " + (", ".join(s["files_written"]) or "none (by Write/Edit tools)"))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("traces", nargs="+", type=Path)
    ap.add_argument("--skill", help="count only Skill calls that load this skill as the first Skill call")
    ap.add_argument("--json", action="store_true", help="print one JSON object per trace instead of text")
    ap.add_argument("--width", type=int, default=110)
    args = ap.parse_args(argv)
    for path in args.traces:
        s = summarize_file(path, args.skill)
        if args.json:
            print(json.dumps({"trace": path.as_posix(), **{k: v for k, v in s.items() if k != "tool_calls"},
                              "tool_calls": [[c["index"], c["name"], short_input(c["input"])] for c in s["tool_calls"]]}))
        else:
            print(render(path.as_posix(), s, args.width))


if __name__ == "__main__":
    sys.exit(main())
