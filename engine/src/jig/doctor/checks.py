"""jig doctor: check that this computer can run Jig, and say what to fix.

Checks: Python version, uv, the Jig engine and its version, the geometry kernel import and its
time, free memory and disk, whether the MCP server starts and lists its tools, and whether a
team config (jig-team.json) and its robot snapshot are found from this folder.

    python scripts/jig_doctor.py                 # from a clone, or anywhere with jig on PATH
    uv run --python 3.12 jig_doctor.py           # a downloaded copy, no Python needed
    python scripts/jig_doctor.py --json          # one JSON document instead of text
    python scripts/jig_doctor.py --engine-python PATH/TO/python   # the environment to check

Standard library only, so it runs before anything is installed. It finds the engine's own
Python from the `jig` command on PATH (or uses this interpreter if it can import jig). Exit code
1 when a check fails (warnings do not fail). It changes nothing.

Inside the engine this is `jig doctor` (engine/src/jig/doctor/checks.py, the canonical copy);
scripts/jig_doctor.py is the same file, kept for use before Jig is installed (a test keeps them
equal). See docs/guide/troubleshooting.md.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

PY_MIN = (3, 12)
PY_KERNEL_MAX = (3, 14)  # the kernel wheels (cadquery-ocp-novtk) exist up to this version
MEM_MIN_GB = 8.0  # spec G9: runs on 8 to 16 GB
MEM_FREE_WARN_GB = 2.0
DISK_FREE_MIN_GB = 1.5
OK, WARN, FAIL = "ok", "warn", "fail"


class Report:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, name: str, status: str, detail: str, fix: str | None = None, **data) -> None:
        self.items.append({"check": name, "status": status, "detail": detail,
                           **({"fix": fix} if fix else {}), **data})

    @property
    def failed(self) -> bool:
        return any(i["status"] == FAIL for i in self.items)


# --- the engine's interpreter ------------------------------------------------------------------

def find_engine_python(given: str | None) -> tuple[str | None, str]:
    if given:
        return given, "given with --engine-python"
    try:
        import jig  # noqa: F401

        return sys.executable, "this interpreter imports jig"
    except ImportError:
        pass
    exe = shutil.which("jig")
    if not exe:
        return None, "no `jig` command on PATH"
    p = Path(exe).resolve()
    if os.name == "nt":
        for cand in (p.parent / "python.exe", p.parent.parent / "python.exe"):
            if cand.exists():
                return str(cand), f"beside {exe}"
        return None, f"found {exe} but no python.exe beside it"
    try:
        first = p.read_bytes()[:400].split(b"\n", 1)[0].decode("utf-8", "replace")
    except OSError:
        first = ""
    if first.startswith("#!"):
        interp = first[2:].strip().split()[0]
        if Path(interp).exists():
            return interp, f"from the first line of {exe}"
    cand = p.parent / "python"
    if cand.exists():
        return str(cand), f"beside {exe}"
    return None, f"found {exe} but could not tell which Python runs it"


def run_py(py: str, code: str, timeout: float = 120.0) -> tuple[int, str, str, float]:
    t = time.perf_counter()
    try:
        p = subprocess.run([py, "-I", "-c", code], capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return 124, "", f"timed out after {timeout:.0f} s", time.perf_counter() - t
    return p.returncode, p.stdout, p.stderr, time.perf_counter() - t


# --- checks ------------------------------------------------------------------------------------

def check_python(r: Report, py: str | None) -> None:
    if py is None:
        return
    rc, out, err, _ = run_py(py, "import sys, platform; print(sys.version_info[:3], platform.machine())")
    if rc != 0:
        r.add("python", FAIL, f"the engine's Python at {py} does not run: {err.strip()[-200:]}",
              "Reinstall Jig (docs/guide/getting-started.md, step 1).")
        return
    ver = tuple(int(x) for x in out.split(")")[0].strip("( ").split(","))
    machine = out.split(")")[1].strip()
    vs = ".".join(map(str, ver))
    if ver[:2] < PY_MIN:
        r.add("python", FAIL, f"Python {vs}; Jig needs {PY_MIN[0]}.{PY_MIN[1]} or newer",
              "Reinstall with `uv tool install --python 3.12 ...` (docs/guide/getting-started.md).")
    elif ver[:2] > PY_KERNEL_MAX:
        r.add("python", WARN, f"Python {vs}: the geometry kernel has no wheels for it yet",
              "Reinstall with `--python 3.12`.")
    else:
        r.add("python", OK, f"Python {vs} ({machine})", version=vs, machine=machine)


def check_uv(r: Report) -> None:
    uv = shutil.which("uv")
    if not uv:
        r.add("uv", WARN, "uv is not on PATH (needed to install, update, and by the plugin's MCP "
              "server and hooks)", "Install uv: docs/guide/getting-started.md, step 1.")
        return
    p = subprocess.run([uv, "--version"], capture_output=True, text=True, check=False)
    r.add("uv", OK, p.stdout.strip() or "found", path=uv)


def check_engine(r: Report, py: str | None, how: str) -> bool:
    if py is None:
        r.add("engine", FAIL, f"Jig engine not found ({how})",
              "Install it: `uv tool install --python 3.12 \"git+https://github.com/amrbhimani/Jig"
              "#subdirectory=engine\"`, then open a new terminal so `jig` is on PATH.")
        return False
    rc, out, err, _ = run_py(py, "import jig, json; from importlib import metadata as m\n"
                                 "try: d = m.version('jig-cad')\nexcept Exception: d = None\n"
                                 "print(json.dumps({'version': jig.__version__, 'dist': d, "
                                 "'path': jig.__file__}))")
    if rc != 0:
        r.add("engine", FAIL, f"`import jig` fails with {py}: {err.strip()[-300:]}",
              "Reinstall Jig (docs/guide/getting-started.md, step 2).")
        return False
    d = json.loads(out)
    note = "" if d["dist"] in (None, d["version"]) else f" (installed metadata says {d['dist']})"
    r.add("engine", OK if not note else WARN, f"jig {d['version']}{note}, {how}",
          None if not note else "Reinstall so the two agree.", version=d["version"], python=py)
    return True


def check_kernel(r: Report, py: str) -> None:
    code = ("import time; t = time.perf_counter(); import build123d as bd; t1 = time.perf_counter();"
            "v = bd.Box(10, 10, 10).volume; print(round(t1 - t, 2), round(v, 3))")
    rc, out, err, wall = run_py(py, code, timeout=300)
    if rc != 0:
        r.add("kernel", FAIL, f"the geometry kernel does not import: {err.strip()[-300:]}",
              "Reinstall Jig with Python 3.12 (docs/guide/getting-started.md, step 2). If it still "
              "fails, open an install issue with this message.")
        return
    import_s, vol = out.split()
    status = OK if float(vol) == 1000.0 else FAIL
    slow = float(import_s) > 10
    r.add("kernel", WARN if slow and status == OK else status,
          f"build123d imports in {import_s} s; a 10 mm cube measures {vol} mm3",
          ("The first import after installing is slow (files being checked and compiled); run "
           "this again. If it stays slow, the MCP server hides it by staying loaded.") if slow else None,
          import_s=float(import_s), wall_s=round(wall, 2))


def _mem_gb() -> tuple[float | None, float | None]:
    """(total, available) in GB, from the operating system, or None."""
    try:
        if sys.platform == "darwin":
            sysctl = shutil.which("sysctl") or "/usr/sbin/sysctl"  # /usr/sbin is often not on PATH
            vm_stat = shutil.which("vm_stat") or "/usr/bin/vm_stat"
            total = int(subprocess.run([sysctl, "-n", "hw.memsize"], capture_output=True,
                                       text=True, check=False).stdout)
            vm = subprocess.run([vm_stat], capture_output=True, text=True, check=False).stdout
            page = int(vm.split("page size of")[1].split()[0])
            pages = {ln.split(":")[0].strip(): int(ln.split(":")[1].strip(" .\n"))
                     for ln in vm.splitlines()[1:] if ":" in ln and ln.split(":")[1].strip(" .").isdigit()}
            avail = sum(pages.get(k, 0) for k in ("Pages free", "Pages inactive",
                                                  "Pages speculative", "Pages purgeable")) * page
            return total / 1e9, avail / 1e9
        if sys.platform.startswith("linux"):
            info = {ln.split(":")[0]: int(ln.split()[1]) * 1024
                    for ln in Path("/proc/meminfo").read_text().splitlines()}
            return info["MemTotal"] / 1e9, info.get("MemAvailable", info["MemFree"]) / 1e9
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.ullTotalPhys / 1e9, m.ullAvailPhys / 1e9
    except Exception:  # noqa: BLE001, S110 - memory is informative only
        pass
    return None, None


def check_memory(r: Report) -> None:
    total, avail = _mem_gb()
    if total is None:
        r.add("memory", WARN, "could not read the memory size on this system")
        return
    detail = f"{total:.1f} GB total, about {avail:.1f} GB free now"
    if total < MEM_MIN_GB - 0.5:
        r.add("memory", WARN, detail + f"; Jig is tested on 16 GB and aimed at {MEM_MIN_GB:.0f} GB",
              "Small robots will work; a whole-robot audit may run out of memory. Close other "
              "programs, or audit one subsystem with --focus.", total_GB=total, free_GB=avail)
    elif avail is not None and avail < MEM_FREE_WARN_GB:
        r.add("memory", WARN, detail + "; a whole-robot audit takes about 1.2 GB",
              "Close other programs before an audit.", total_GB=total, free_GB=avail)
    else:
        r.add("memory", OK, detail, total_GB=round(total, 1), free_GB=round(avail, 1))


def check_disk(r: Report, where: Path) -> None:
    free = shutil.disk_usage(where).free / 1e9
    status = OK if free >= DISK_FREE_MIN_GB else WARN
    r.add("disk", status, f"{free:.1f} GB free where you are",
          None if status == OK else "Jig needs about 0.7 GB to install, plus room for snapshots "
          "and pictures. Free some space.", free_GB=round(free, 1))


def _reader(stream, q: queue.Queue) -> None:
    for line in iter(stream.readline, ""):
        q.put(line)
    q.put(None)


def check_mcp(r: Report, py: str, timeout: float = 90.0) -> None:
    """Start `jig mcp`, initialize it over stdio and list its tools, as Claude Code would."""
    t0 = time.perf_counter()
    try:
        p = subprocess.Popen([py, "-I", "-m", "jig.cli", "mcp"], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             encoding="utf-8")
    except OSError as e:
        r.add("mcp", FAIL, f"could not start the MCP server: {e}", "Reinstall Jig.")
        return
    q: queue.Queue = queue.Queue()
    threading.Thread(target=_reader, args=(p.stdout, q), daemon=True).start()

    def send(obj):
        p.stdin.write(json.dumps(obj) + "\n")
        p.stdin.flush()

    def wait_for(msg_id):
        end = time.perf_counter() + timeout
        while time.perf_counter() < end:
            try:
                line = q.get(timeout=max(0.1, end - time.perf_counter()))
            except queue.Empty:
                break
            if line is None:
                break
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if msg.get("id") == msg_id:
                return msg
        return None

    try:
        send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
              "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                         "clientInfo": {"name": "jig-doctor", "version": "1"}}})
        init = wait_for(1)
        if init is None or "result" not in init:
            err = p.stderr.read()[-300:] if p.poll() is not None else ""
            r.add("mcp", FAIL, f"the MCP server did not answer initialize in {timeout:.0f} s {err}",
                  "Run `jig mcp` in a terminal to see its error; reinstall if it fails to import.")
            return
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = wait_for(2)
        n = len((tools or {}).get("result", {}).get("tools", []))
        dt = time.perf_counter() - t0
        server = init["result"].get("serverInfo", {})
        if n == 0:
            r.add("mcp", FAIL, "the MCP server started but listed no tools", "Reinstall Jig.")
        else:
            r.add("mcp", OK, f"MCP server '{server.get('name', '?')}' starts and lists {n} tools "
                  f"({dt:.1f} s)", tools_count=n, time_s=round(dt, 2))
    finally:
        try:
            p.stdin.close()
            p.wait(timeout=10)
        except Exception:  # noqa: BLE001
            p.kill()


def _find_up(start: Path, name: str) -> Path | None:
    for d in [start, *start.parents]:
        if (d / name).is_file():
            return d / name
    return None


def check_team(r: Report, where: Path) -> None:
    cfg = _find_up(where, "jig-team.json")
    if cfg is None:
        r.add("team config", WARN, "no jig-team.json in this folder or above it",
              "Fine for trying Jig on the test robot. For your own robot, run Claude Code from "
              "your team's folder and let Jig set it up (docs/guide/your-robot.md).")
        return
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
    except ValueError as e:
        r.add("team config", FAIL, f"{cfg} is not valid JSON: {e}",
              "Fix the file (a missing comma or quote); docs/guide/your-robot.md shows one.")
        return
    missing = [k for k in ("team", "fusion", "printer") if k not in data]
    r.add("team config", WARN if missing else OK,
          f"{cfg} (format {data.get('jig_team_version', 1)})"
          + (f"; missing {', '.join(missing)}" if missing else ""),
          "Add the missing sections (docs/guide/your-robot.md)." if missing else None,
          path=str(cfg))
    snap_rel = (data.get("jig") or {}).get("snapshot")
    if not snap_rel:
        r.add("snapshot", WARN, "the team config names no robot snapshot (jig.snapshot)",
              "Import your robot (docs/guide/your-robot.md), then set jig.snapshot.")
        return
    snap = (cfg.parent / snap_rel).resolve()
    manifest = snap / "manifest.json"
    if not manifest.is_file():
        r.add("snapshot", WARN, f"no snapshot at {snap_rel}",
              "Import your robot from Fusion (docs/guide/your-robot.md), or fix jig.snapshot.")
        return
    try:
        m = json.loads(manifest.read_text(encoding="utf-8"))
    except ValueError:
        m = {}
    age_days = (time.time() - manifest.stat().st_mtime) / 86400
    r.add("snapshot", OK if age_days < 14 else WARN,
          f"{snap_rel}: imported {age_days:.0f} days ago" + (f", robot {m.get('robot', {}).get('name')}"
                                                            if isinstance(m.get("robot"), dict) else ""),
          None if age_days < 14 else "If the robot changed in Fusion since, re-import it "
          "(docs/guide/your-robot.md, keeping the snapshot current).", path=str(snap))
    git = shutil.which("git")
    if git:
        inside = subprocess.run([git, "-C", str(cfg.parent), "rev-parse", "--is-inside-work-tree"],
                                capture_output=True, text=True, check=False).stdout.strip() == "true"
        if inside:
            ign = subprocess.run([git, "-C", str(cfg.parent), "check-ignore", "-q", str(snap)], check=False)
            if ign.returncode != 0:
                r.add("snapshot privacy", WARN, "the snapshot folder is inside a git repository "
                      "and not ignored", "If the repository is public, add the snapshot folder to "
                      ".gitignore: it holds your robot.")
            else:
                r.add("snapshot privacy", OK, "the snapshot folder is ignored by git")


# --- main --------------------------------------------------------------------------------------

def run(engine_python: str | None = None, skip_mcp: bool = False, where: Path | None = None) -> Report:
    """Every check, in order. engine_python: the environment to check (default: found from PATH)."""
    r = Report()
    where = where or Path.cwd()
    r.add("system", OK, f"{platform.system()} {platform.release()} ({platform.machine()})")
    py, how = find_engine_python(engine_python)
    check_uv(r)
    if check_engine(r, py, how):
        check_python(r, py)
        check_kernel(r, py)
        if not skip_mcp:
            check_mcp(r, py)
    check_memory(r)
    check_disk(r, where)
    check_team(r, where)
    return r


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--engine-python", help="the Python of the environment Jig is installed in")
    ap.add_argument("--json", action="store_true", help="print one JSON document")
    ap.add_argument("--skip-mcp", action="store_true", help="do not start the MCP server")
    args = ap.parse_args(argv)
    r = run(args.engine_python, args.skip_mcp)
    if args.json:
        print(json.dumps({"ok": not r.failed, "checks": r.items}, indent=1))
    else:
        mark = {OK: "ok  ", WARN: "warn", FAIL: "FAIL"}
        for i in r.items:
            print(f"[{mark[i['status']]}] {i['check']}: {i['detail']}")
            if i.get("fix"):
                print(f"       fix: {i['fix']}")
        n_w = sum(i["status"] == WARN for i in r.items)
        print("\nJig is ready." if not r.failed else "\nJig is not ready: fix the FAIL lines above.",
              f"({n_w} warning{'s' if n_w != 1 else ''})" if n_w else "")
    return 1 if r.failed else 0


if __name__ == "__main__":
    sys.exit(main())
