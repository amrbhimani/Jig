"""Lets a rehearsal agent call the plugin's real MCP server from a shell.

    python3 mcp-bridge.py serve <plugin/.mcp.json> <work folder> <socket> <log.jsonl>   (keep running)
    python3 mcp-bridge.py tools <socket> [name]          the tool list, or one tool's description and schema
    python3 mcp-bridge.py call <socket> <tool> '<json arguments>' [agent name]

`serve` starts the server exactly as .mcp.json says, JIG_ENGINE_SOURCE from the environment
included, in the work folder (Claude Code starts it in the team's folder), and passes calls on one
at a time. So an agent meets the real tool names, argument names, replies and errors, which the
`jig` command line does not show it. Each call is logged: time, agent, tool, arguments, seconds,
size of the reply, whether it was an error.
"""
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time


def expand(arg):
    """Claude Code's ${NAME:-default} in .mcp.json."""
    return re.sub(r"\$\{(\w+):-([^}]*)\}", lambda m: os.environ.get(m[1]) or m[2], arg)


def serve(mcp_json, work, sock_path, log_path):
    cfg = json.load(open(mcp_json))["mcpServers"]["jig"]
    cmd = [cfg["command"], *map(expand, cfg["args"])]
    print("server:", " ".join(cmd), flush=True)
    t0 = time.time()
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(log_path + ".stderr", "w"), text=True, cwd=work)
    lock, last = threading.Lock(), [0]

    def rpc(method, params):
        with lock:
            last[0] += 1
            n = last[0]
            p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": n, "method": method, "params": params}) + "\n")
            p.stdin.flush()
            for line in p.stdout:
                msg = json.loads(line)
                if msg.get("id") == n:
                    return msg
        raise SystemExit("the server closed; see the .stderr file beside the log")

    rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "rehearsal-bridge", "version": "1"}})
    p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
    p.stdin.flush()
    tools = rpc("tools/list", {})["result"]["tools"]
    print(f"ready in {time.time() - t0:.1f} s, {len(tools)} tools", flush=True)

    def handle(conn):
        with conn, conn.makefile("rw", encoding="utf-8") as f:
            req = json.loads(f.readline())
            if req["op"] == "tools":
                f.write(json.dumps({"tools": tools}) + "\n")
                return
            t = time.time()
            msg = rpc("tools/call", {"name": req["tool"], "arguments": req["arguments"]})
            res = msg.get("result") or {"isError": True, "content": [{"type": "text", "text": json.dumps(msg.get("error"))}]}
            text = "".join(c.get("text", "") for c in res["content"] if c.get("type") == "text")
            with open(log_path, "a") as log:
                log.write(json.dumps({"at": round(t, 1), "agent": req.get("agent"), "tool": req["tool"], "arguments": req["arguments"],
                                      "s": round(time.time() - t, 1), "chars": len(text), "error": bool(res.get("isError")),
                                      "reply": text[:600]}) + "\n")
            f.write(json.dumps({"text": text, "error": bool(res.get("isError"))}) + "\n")

    s = socket.socket(socket.AF_UNIX)
    if os.path.exists(sock_path):
        os.unlink(sock_path)
    s.bind(sock_path)
    s.listen(8)
    while True:
        threading.Thread(target=handle, args=(s.accept()[0],), daemon=True).start()


def ask(sock_path, req):
    s = socket.socket(socket.AF_UNIX)
    s.connect(sock_path)
    with s, s.makefile("rw", encoding="utf-8") as f:
        f.write(json.dumps(req) + "\n")
        f.flush()
        return json.loads(f.readline())


if __name__ == "__main__":
    op, *a = sys.argv[1:]
    if op == "serve":
        serve(*a)
    elif op == "tools":
        for t in ask(a[0], {"op": "tools"})["tools"]:
            if len(a) == 1:
                print(t["name"], "-", t["description"].split("\n")[0][:160])
            elif t["name"] == a[1]:
                print(t["description"], json.dumps(t["inputSchema"], indent=1), sep="\n")
    else:
        r = ask(a[0], {"op": "call", "tool": a[1], "arguments": json.loads(a[2] if len(a) > 2 else "{}"), "agent": a[3] if len(a) > 3 else None})
        print(r["text"])
        sys.exit(1 if r["error"] else 0)
