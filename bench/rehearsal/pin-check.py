"""Check the plugin's engine pin the way an installed plugin runs it.

usage: python3 pin-check.py <plugin/.mcp.json> <empty work folder> <a part .yaml>

Starts the MCP server exactly as .mcp.json says (JIG_ENGINE_SOURCE unset, so uvx resolves the
pinned commit and its dependencies fresh), then calls tools that need the geometry kernel:
`doctor` (its kernel check builds a 10 mm cube), `build` on the given part, `testrobot_make`,
`snapshot_info` and `snapshot_measure` on the test robot. Listing the tools is not enough: a
server can start and list every tool while the kernel fails to import (build123d 0.15 dropped
OCP, 2026-12-18). Exits 1 if any call fails.
"""
import json
import os
import subprocess
import sys
import time

mcp_json, work, part = sys.argv[1], os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
cfg = json.load(open(mcp_json))["mcpServers"]["jig"]
env = {k: v for k, v in os.environ.items() if k != "JIG_ENGINE_SOURCE"}
args = [a[len("${JIG_ENGINE_SOURCE:-"):-1] if a.startswith("${JIG_ENGINE_SOURCE:-") else a for a in cfg["args"]]
os.makedirs(work, exist_ok=True)
print("server:", cfg["command"], " ".join(args))
t0 = time.time()
p = subprocess.Popen([cfg["command"], *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     stderr=open(os.path.join(work, "server-stderr.txt"), "w"), text=True, env=env, cwd=work)


def send(msg):
    p.stdin.write(json.dumps(msg) + "\n")
    p.stdin.flush()


def recv(i):
    while True:
        line = p.stdout.readline()
        if not line:
            sys.exit("the server closed; see server-stderr.txt")
        msg = json.loads(line)
        if msg.get("id") == i:
            return msg


send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
      "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "pin-check", "version": "1"}}})
print("initialize:", recv(1)["result"]["serverInfo"], "%.1f s" % (time.time() - t0))
send({"jsonrpc": "2.0", "method": "notifications/initialized"})
robot = os.path.join(work, "robot")
calls = [
    ("doctor", {}),
    ("build", {"part": part}),
    ("testrobot_make", {"out_dir": robot}),
    ("snapshot_info", {"dir": os.path.join(robot, "snapshot")}),
    ("snapshot_measure", {"dir": os.path.join(robot, "snapshot"), "what": "distance",
                          "args": ["Transfer:1+Whip Hub:1", "Transfer:1+Transfer Side Plate:1"]}),
]
failed = 0
for n, (name, arguments) in enumerate(calls, start=2):
    t = time.time()
    send({"jsonrpc": "2.0", "id": n, "method": "tools/call", "params": {"name": name, "arguments": arguments}})
    result = recv(n)["result"]
    text = "".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
    bad = result.get("isError") or not text.startswith('{"ok":true')
    failed += bool(bad)
    print("%-17s %s %.1f s  %s" % (name, "FAIL" if bad else "ok", time.time() - t, text[:300]))
p.stdin.close()
p.terminate()
sys.exit(1 if failed else 0)
