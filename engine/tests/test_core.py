import io

from jig.cli import main
from jig.core import JigError, emit


def test_emit_is_compact_and_rounded():
    out = io.StringIO()
    emit({"clearance_mm": 4.123456789, "ok": True}, stream=out)
    assert out.getvalue() == '{"clearance_mm":4.1235,"ok":true}\n'


def test_error_shape():
    err = JigError("selector_no_match", "nothing matched", selector="base.top")
    assert err.to_dict() == {
        "ok": False,
        "error": {"code": "selector_no_match", "message": "nothing matched", "selector": "base.top"},
    }


def test_cli_without_command_prints_help(capsys):
    assert main([]) == 2
    assert "usage: jig" in capsys.readouterr().out
