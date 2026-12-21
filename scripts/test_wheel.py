"""Install a built Jig wheel into a fresh environment and test the installed package.

Not the source tree: the tests and examples are copied into a scratch folder, so `import jig`
can only find the installed wheel (a test added to the copy checks that). Then it runs the
commands that need the engine's data files from the installed wheel: physics data, the rules
file, the viewer page, FORMAT.md, the Fusion runtimes.

    uv build engine                     # or: cd engine && uv build
    python scripts/test_wheel.py engine/dist/jig_cad-*.whl
    python scripts/test_wheel.py --smoke-only engine/dist/jig_cad-*.whl   # skip pytest

Needs uv on PATH. Standard library only. Exit code 0 when everything passed.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine"

INSTALLED_CHECK = '''\
"""Added by scripts/test_wheel.py: the tests must run against the installed wheel."""
import sysconfig
from pathlib import Path

import jig


def test_jig_is_the_installed_wheel():
    site = Path(sysconfig.get_paths()["purelib"]).resolve()
    assert Path(jig.__file__).resolve().is_relative_to(site), jig.__file__
'''

# Each smoke check: a name, the command, and a test on its JSON output.
SMOKE = [
    ("version", ["jig", "--version"], None),
    ("physics data", ["jig", "physics", "run", "motor_table", "--json", "{}"],
     lambda d: d["ok"] and len(d["values"]["motors"]) > 0),
    ("physics printed material", ["jig", "physics", "run", "printed_allowable", "--json",
                                  '{"material": "bambu_petg_basic"}'], lambda d: d["ok"]),
    ("rules file", ["python", "-I", "-c",
                    ("import json; from jig import audit; r = audit.load_rules(); "
                    "print(json.dumps({'ok': bool(r)}))")], lambda d: d["ok"]),
    ("snapshot FORMAT.md", ["python", "-I", "-c",
                            ("import json; from importlib import resources; "
                            "f = resources.files('jig.snapshot') / 'FORMAT.md'; "
                            "print(json.dumps({'ok': f.is_file() and len(f.read_text('utf-8')) > 1000}))")],
     lambda d: d["ok"]),
    ("build", ["jig", "build", "examples/parts/motor-bracket.yaml"],
     lambda d: abs(d["volume_mm3"] - 8946.301) < 0.01),
    ("viewer page", ["jig", "view", "examples/parts/spacer.yaml", "-o", "out/spacer.html"],
     lambda d: d["ok"] and d["bytes"] > 10_000),
    ("Fusion runtime", ["jig", "fusion-script", "examples/parts/motor-bracket.yaml", "-o",
                        "out/bracket_fusion.py", "--local-config", "out/jig-local.json"],
     lambda d: d["ok"]),
    ("test robot", ["jig", "testrobot", "make", "out/robot"], lambda d: d["ok"]),
    ("audit rules and mass", ["jig", "audit", "out/robot/snapshot", "--checks", "rules,mass"],
     lambda d: d["ok"] and d["counts"]["blocker"] >= 2),
    ("render", ["jig", "render", "--snapshot", "out/robot/snapshot", "--views", "iso",
                "--out", "out/pics"], lambda d: d["ok"]),
]


def _run(cmd, cwd, env, timeout=1800):
    t = time.perf_counter()
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False)
    return p, time.perf_counter() - t


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("wheel", nargs="?", help="wheel file (default: newest in engine/dist)")
    ap.add_argument("--python", default="3.12")
    ap.add_argument("--workdir", help="scratch folder (default: a new temporary one)")
    ap.add_argument("--smoke-only", action="store_true", help="skip the test suite")
    ap.add_argument("--pytest-args", default="-q", help='extra pytest arguments, e.g. "-q -x"')
    ap.add_argument("--keep", action="store_true", help="keep the scratch folder")
    args = ap.parse_args(argv)

    wheel = args.wheel or max(glob.glob(str(ENGINE / "dist" / "*.whl")), key=os.path.getmtime,
                              default=None)
    if not wheel:
        print("no wheel: run `uv build` in engine/ first")
        return 2
    wheel = str(Path(wheel).resolve())
    work = Path(args.workdir or tempfile.mkdtemp(prefix="jig-wheel-")).resolve()
    work.mkdir(parents=True, exist_ok=True)
    venv = work / "venv"
    bindir = venv / ("Scripts" if os.name == "nt" else "bin")
    py = bindir / ("python.exe" if os.name == "nt" else "python")
    results: dict = {"wheel": Path(wheel).name, "workdir": str(work), "steps": {}}
    env = {k: v for k, v in os.environ.items() if not k.startswith(("VIRTUAL_ENV", "PYTHONPATH"))}
    env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
    env["PYTHONUTF8"] = "1"

    def step(name, cmd, cwd=work, timeout=1800):
        p, dt = _run(cmd, cwd, env, timeout)
        results["steps"][name] = {"ok": p.returncode == 0, "time_s": round(dt, 1)}
        print(f"[{'ok' if p.returncode == 0 else 'FAIL'}] {name} ({dt:.1f} s)", flush=True)
        if p.returncode != 0:
            print(p.stdout[-4000:], p.stderr[-4000:], sep="\n")
        return p

    ok = step("make environment", ["uv", "venv", "--python", args.python, str(venv)]).returncode == 0
    ok = ok and step("install wheel", ["uv", "pip", "install", "--python", str(py), wheel,
                                       "pytest>=9.2.0"]).returncode == 0
    if not ok:
        return 1

    # A copy of the tests and examples, laid out as in the repo, with no source package.
    proj = work / "engine"
    if proj.exists():
        shutil.rmtree(proj)
    shutil.copytree(ENGINE / "tests", proj / "tests",
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    shutil.copytree(ENGINE / "examples", proj / "examples")
    shutil.copy2(ENGINE / "pyproject.toml", proj / "pyproject.toml")  # pytest settings only
    (work / "docs").mkdir(exist_ok=True)
    shutil.copy2(ROOT / "docs" / "brief-format.md", work / "docs" / "brief-format.md")
    # Repository files some tests compare with the engine: the plugin's skills (part numbers, format
    # copies), the standalone doctor and the format-trial parts the Fusion export suite includes.
    for rel in ("plugin", "bench/format-trial/key"):
        if (work / rel).exists():
            shutil.rmtree(work / rel)
        shutil.copytree(ROOT / rel, work / rel, ignore=shutil.ignore_patterns("__pycache__", "runs"))
    # The part whose export digest tests/fusion/test_place_digest.py pins.
    rotor = Path("bench/rehearsal/runs/run2e/brief/parts/finger-rotor-a.yaml")
    (work / rotor.parent).mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / rotor, work / rotor)
    (work / "scripts").mkdir(exist_ok=True)
    shutil.copy2(ROOT / "scripts" / "jig_doctor.py", work / "scripts" / "jig_doctor.py")
    (proj / "tests" / "test_zz_installed_wheel.py").write_text(INSTALLED_CHECK, encoding="utf-8")
    # tests/pipeline/test_errors.py reads the package source at src/jig: point it at the
    # installed copy, so it checks what was shipped.
    site = subprocess.run([str(py), "-I", "-c", "import jig, os; print(os.path.dirname(jig.__file__))"],
                          capture_output=True, text=True, check=True).stdout.strip()
    shutil.copytree(site, proj / "src" / "jig", ignore=shutil.ignore_patterns("__pycache__"))
    (proj / "out").mkdir(exist_ok=True)
    # Placeholder sandbox names: the script writer needs the file; nothing here talks to Fusion.
    (proj / "out" / "jig-local.json").write_text(json.dumps({"fusion": {
        "sandbox_hub": "HUB", "sandbox_project": "PROJECT", "sandbox_folders": ["parts"],
        "team_hub_read_only": "TEAM_HUB", "team_project_read_only": "TEAM_PROJECT"}}), encoding="utf-8")

    failed = []
    for name, cmd, check in SMOKE:
        # Name the venv's own programs: on Windows a bare name is looked up on the parent's
        # PATH, not the PATH passed in env, so "jig" would not be found.
        exe = {"python": str(py), "jig": str(bindir / ("jig.exe" if os.name == "nt" else "jig"))}
        cmd = [exe.get(c, c) if i == 0 else c for i, c in enumerate(cmd)]
        p = step(f"smoke: {name}", cmd, cwd=proj, timeout=600)
        good = p.returncode == 0
        if good and check is not None:
            try:
                good = bool(check(json.loads(p.stdout.strip().splitlines()[-1])))
            except Exception as e:  # noqa: BLE001 - report any shape problem as a failure
                print(f"    output check failed: {e}: {p.stdout[-500:]}")
                good = False
            results["steps"][f"smoke: {name}"]["ok"] = good
        if not good:
            failed.append(name)
    if not args.smoke_only:
        p = step("pytest (installed wheel)",
                 [str(py), "-I", "-X", "utf8", "-m", "pytest", "-p", "no:cacheprovider", *args.pytest_args.split()],
                 cwd=proj, timeout=3600)
        print(p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "")
        results["pytest_tail"] = p.stdout.strip().splitlines()[-1:] if p.stdout else []
        if p.returncode != 0:
            failed.append("pytest")
    results["failed"] = failed
    (work / "wheel-test.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(json.dumps({"ok": not failed, "failed": failed, "report": str(work / "wheel-test.json")}))
    if not args.keep and not args.workdir and not failed:
        shutil.rmtree(work, ignore_errors=True)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
