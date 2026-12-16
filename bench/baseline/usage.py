"""Token use of a subagent run from its Claude Code transcript (JSONL): never prints content.

usage.py TRANSCRIPT.jsonl -> JSON: assistant turns, tool calls, and token sums. 'processed' is
input + cache reads + cache writes + output summed over every model call (what the run costs);
'last_context' is the size of the final call's context (what the harness reports per subagent)."""
import json
import sys

seen = {}
tools = 0
for line in open(sys.argv[1], encoding="utf-8"):
    try:
        e = json.loads(line)
    except ValueError:
        continue
    m = e.get("message") or {}
    if e.get("type") != "assistant" or not isinstance(m, dict):
        continue
    mid = m.get("id") or e.get("uuid")
    u = m.get("usage") or {}
    seen[mid] = u  # one model call can be split over several lines; keep the last usage
    for c in m.get("content") or []:
        if isinstance(c, dict) and c.get("type") == "tool_use":
            tools += 1
tot = {"input": 0, "cache_read": 0, "cache_write": 0, "output": 0}
last = 0
for u in seen.values():
    tot["input"] += u.get("input_tokens", 0)
    tot["cache_read"] += u.get("cache_read_input_tokens", 0)
    tot["cache_write"] += u.get("cache_creation_input_tokens", 0)
    tot["output"] += u.get("output_tokens", 0)
    last = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("output_tokens", 0)
print(json.dumps({"model_calls": len(seen), "tool_calls": tools, "processed": sum(tot.values()), **tot,
                  "last_context": last}))
