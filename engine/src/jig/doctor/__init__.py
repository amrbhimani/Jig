"""`jig doctor`: check that this computer can run Jig, and say what to fix.

checks.py is standard library only (it also runs as scripts/jig_doctor.py before anything is
installed). Public API: checks.run(engine_python=None, skip_mcp=False) -> Report with .items
(each {check, status ok|warn|fail, detail, fix?}) and .failed.
"""
