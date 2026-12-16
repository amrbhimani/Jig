"""Summarise one agent's JSONL transcript: tokens, active time (prompt to last reply, summed over turns), tool calls, and its messages.

    python usage.py <transcript.jsonl> [--text OUT.md]

Tokens are summed over the agent's API calls: input (uncached), cache writes, cache reads and
output. "processed" = all four, the number comparable to a context-heavy builder's cost.
With --text, writes the agent's user/assistant text turns (tool calls as one line each) to OUT.md.
"""
import argparse
import json
from datetime import datetime


def ts(e):
    t = e.get("timestamp")
    return datetime.fromisoformat(t.replace("Z", "+00:00")) if t else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("--text")
    ap.add_argument("--since", help="ISO time: only entries at or after it (one turn of a resumed agent)")
    a = ap.parse_args()
    since = datetime.fromisoformat(a.since.replace("Z", "+00:00")) if a.since else None
    rows = [json.loads(ln) for ln in open(a.jsonl, encoding="utf-8") if ln.strip()]
    if since:
        rows = [e for e in rows if ts(e) and ts(e) >= since]
    seen, tot, tools, times, model = set(), dict(input=0, cache_write=0, cache_read=0, output=0), 0, [], set()
    lines = []
    for e in rows:
        t = ts(e)
        m = e.get("message") or {}
        if t and e.get("type") in ("user", "assistant"):
            c = m.get("content")
            prompt = isinstance(c, str) or any(b.get("type") == "text" for b in (c or []) if isinstance(b, dict))
            times.append((t, e.get("type") == "user" and prompt))
        if e.get("type") == "assistant":
            mid = m.get("id")
            u = m.get("usage") or {}
            if mid and mid not in seen:
                seen.add(mid)
                tot["input"] += u.get("input_tokens", 0)
                tot["cache_write"] += u.get("cache_creation_input_tokens", 0)
                tot["cache_read"] += u.get("cache_read_input_tokens", 0)
                tot["output"] += u.get("output_tokens", 0)
                if m.get("model"):
                    model.add(m["model"])
            for b in m.get("content") or []:
                if b.get("type") == "tool_use":
                    tools += 1
                    inp = b.get("input") or {}
                    desc = inp.get("command") or inp.get("file_path") or inp.get("pattern") or ""
                    lines.append(f"- tool `{b.get('name')}`: {str(desc)[:200]}")
                elif b.get("type") == "text" and b.get("text", "").strip():
                    lines.append(f"\n**assistant:**\n\n{b['text']}\n")
        elif e.get("type") == "user":
            c = m.get("content")
            if isinstance(c, str):
                lines.append(f"\n**user (prompt):**\n\n{c}\n")
            elif isinstance(c, list):
                for b in c:
                    if b.get("type") == "text":
                        lines.append(f"\n**user (prompt):**\n\n{b['text']}\n")
    # Active time: from each prompt (a user text message) to the agent's last entry before the
    # next prompt, so a resumed agent's idle wait between turns is not counted.
    active, start, last = 0.0, None, None
    for t, is_prompt in times:
        if is_prompt:
            if start and last:
                active += (last - start).total_seconds()
            start = t
        last = t
    if start and last:
        active += (last - start).total_seconds()
    out = {"api_calls": len(seen), "tool_calls": tools, "active_s": round(active, 1), "turns": sum(p for _, p in times), "models": sorted(model),
           **{f"{k}_tokens": v for k, v in tot.items()}, "processed_tokens": sum(tot.values())}
    print(json.dumps(out))
    if a.text:
        with open(a.text, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
