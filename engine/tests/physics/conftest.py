import pytest

from jig.core import JigError
from jig.physics.catalog import run as _run


@pytest.fixture
def run():
    """Run a calculation by name and return its JSON dict."""

    def _go(name, **inputs):
        return _run(name, inputs).to_dict()

    return _go


@pytest.fixture
def fails():
    """Assert a calculation raises JigError with the given code."""

    def _go(code, name, **inputs):
        with pytest.raises(JigError) as exc:
            _run(name, inputs)
        assert exc.value.code == code, exc.value.to_dict()
        return exc.value

    return _go
