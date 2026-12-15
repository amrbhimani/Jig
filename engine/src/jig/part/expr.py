"""Dimension expressions: parameters and arithmetic only, in a form Fusion also accepts.

Grammar (whitespace ignored):

    expr   := term (('+' | '-') term)*
    term   := unary (('*' | '/') unary)*
    unary  := '-' unary | atom
    atom   := NUMBER | NAME | '(' expr ')'

Every expression is checked for units: a parameter is a length (mm), an angle (deg) or a plain
number (unit ''). Adding a length to an angle, or multiplying two lengths, is an error, because
Fusion would reject the same expression. A bare number added to a length counts as a length (Fusion
reads it in the document's units, which the Fusion script sets to mm).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from jig.core import JigError

# Units a parameter may carry, and what kind of quantity each is.
UNITS = {"mm": "length", "deg": "angle", "": "number"}

# Names Fusion reserves (units and functions): a parameter may not use them.
RESERVED = {
    "mm", "cm", "m", "in", "ft", "um", "km", "mi", "yd", "mil", "nm",
    "deg", "rad", "grad", "pi", "e", "g", "kg", "lb", "s", "min", "hr",
    "sin", "cos", "tan", "asin", "acos", "atan", "sqrt", "abs", "floor", "ceil", "round",
    "exp", "ln", "log", "pow", "max", "sign", "cosh", "sinh", "tanh",
}

NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_TOKEN_RE = re.compile(r"\s*(?:(\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?)|([A-Za-z_][A-Za-z0-9_]*)|(.))")


# ---------- syntax tree ----------

@dataclass(frozen=True)
class Num:
    value: float


@dataclass(frozen=True)
class Name:
    name: str


@dataclass(frozen=True)
class Neg:
    arg: object


@dataclass(frozen=True)
class Bin:
    op: str
    left: object
    right: object


_PREC = {"+": 1, "-": 1, "*": 2, "/": 2}


def _tokens(text: str) -> list[tuple[str, str]]:
    out = []
    pos = 0
    text = text.strip()
    while pos < len(text):
        m = _TOKEN_RE.match(text, pos)
        if m is None or m.end() == pos:
            break
        num, name, other = m.groups()
        if num is not None:
            out.append(("num", num))
        elif name is not None:
            out.append(("name", name))
        elif other is not None and other.strip():
            out.append(("op", other))
        pos = m.end()
    return out


class _Parser:
    def __init__(self, text: str):
        self.text = text
        self.toks = _tokens(text)
        self.i = 0

    def fail(self, why: str):
        raise ValueError(f"{why} in expression {self.text!r}")

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def take(self):
        t = self.peek()
        self.i += 1
        return t

    def parse(self):
        if not self.toks:
            self.fail("empty value")
        node = self.expr()
        if self.i != len(self.toks):
            self.fail(f"unexpected {self.peek()[1]!r}")
        return node

    def expr(self):
        node = self.term()
        while self.peek() in (("op", "+"), ("op", "-")):
            op = self.take()[1]
            node = Bin(op, node, self.term())
        return node

    def term(self):
        node = self.unary()
        while self.peek() in (("op", "*"), ("op", "/")):
            op = self.take()[1]
            node = Bin(op, node, self.unary())
        return node

    def unary(self):
        if self.peek() == ("op", "-"):
            self.take()
            return Neg(self.unary())
        if self.peek() == ("op", "+"):
            self.take()
            return self.unary()
        return self.atom()

    def atom(self):
        kind, val = self.take()
        if kind == "num":
            return Num(float(val))
        if kind == "name":
            if self.peek() == ("op", "("):
                self.fail(f"functions such as {val}() are not allowed (parameters and arithmetic only)")
            return Name(val)
        if (kind, val) == ("op", "("):
            node = self.expr()
            if self.take() != ("op", ")"):
                self.fail("missing ')'")
            return node
        if kind is None:
            self.fail("expression ends too early")
        self.fail(f"unexpected {val!r}")


def parse(text: str | float) -> object:
    """Parse an expression (or a plain number) into a tree. Raises ValueError with a readable message."""
    if isinstance(text, bool):
        raise TypeError(f"expected a number or expression, got {text!r}")
    if isinstance(text, (int, float)):
        return Num(float(text))
    if not isinstance(text, str):
        raise TypeError(f"expected a number or expression, got {text!r}")
    return _Parser(text).parse()


def names(node) -> set[str]:
    if isinstance(node, Name):
        return {node.name}
    if isinstance(node, Neg):
        return names(node.arg)
    if isinstance(node, Bin):
        return names(node.left) | names(node.right)
    return set()


# ---------- evaluation with unit checking ----------
# A unit is a pair (length power, angle power); a bare number is a "free" number that takes the
# unit of whatever it is added to (as Fusion does with document units).

_FREE = "free"


def _ev(node, env: dict[str, float], units: dict[str, str]):
    if isinstance(node, Num):
        return node.value, _FREE
    if isinstance(node, Name):
        if node.name not in env:
            raise ValueError(f"unknown parameter {node.name!r}")
        u = units.get(node.name, "")
        dim = {"mm": (1, 0), "deg": (0, 1), "": (0, 0)}[u]
        return env[node.name], dim
    if isinstance(node, Neg):
        v, d = _ev(node.arg, env, units)
        return -v, d
    a, da = _ev(node.left, env, units)
    b, db = _ev(node.right, env, units)
    if node.op in "+-":
        if da == _FREE:
            d = db
        elif db == _FREE or da == db:
            d = da
        else:
            raise ValueError(f"cannot add or subtract {_dim_name(da)} and {_dim_name(db)}")
        return (a + b if node.op == "+" else a - b), d
    if node.op == "*":
        if da == _FREE or db == _FREE:
            d = db if da == _FREE else da
        else:
            d = (da[0] + db[0], da[1] + db[1])
        return a * b, d
    if b == 0:
        raise ValueError("division by zero")
    if db == _FREE:
        d = da
    elif da == _FREE:
        d = (-db[0], -db[1]) if db != (0, 0) else _FREE
    else:
        d = (da[0] - db[0], da[1] - db[1])
    return a / b, d


def _dim_name(d) -> str:
    return {(1, 0): "a length (mm)", (0, 1): "an angle (deg)", (0, 0): "a plain number", _FREE: "a number"}.get(
        d, f"mm^{d[0]} deg^{d[1]}" if d != _FREE else "a number"
    )


KIND_DIM = {"length": (1, 0), "angle": (0, 1), "number": (0, 0)}


def evaluate(node, env: dict[str, float], units: dict[str, str], kind: str) -> float:
    """Value of an expression. `kind` is what the field needs: 'length', 'angle' or 'number'."""
    v, d = _ev(node, env, units)
    if d != _FREE and d != KIND_DIM[kind]:
        raise ValueError(f"gives {_dim_name(d)} but this field needs {_dim_name(KIND_DIM[kind])}")
    return v


# ---------- printing (Fusion expression text) ----------

def to_text(node, parent_prec: int = 0, right: bool = False) -> str:
    if isinstance(node, Num):
        return _fmt_num(node.value)
    if isinstance(node, Name):
        return node.name
    if isinstance(node, Neg):
        inner = to_text(node.arg, 3)
        s = "-" + inner
        return f"({s})" if right else s
    p = _PREC[node.op]
    s = f"{to_text(node.left, p)} {node.op} {to_text(node.right, p, right=True)}"
    if p < parent_prec or (right and p == parent_prec):
        s = f"({s})"
    return s


def _fmt_num(v: float) -> str:
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    return repr(v)


def neg(node):
    """-node, simplified so the text stays readable (a - b becomes b - a, --x becomes x)."""
    if isinstance(node, Neg):
        return node.arg
    if isinstance(node, Num):
        return Num(-node.value)
    if isinstance(node, Bin) and node.op == "-":
        return Bin("-", node.right, node.left)
    if isinstance(node, Bin) and node.op in "*/" and isinstance(node.left, Neg):
        return Bin(node.op, node.left.arg, node.right)
    if isinstance(node, Bin) and node.op in "*/" and isinstance(node.left, Num):
        return Bin(node.op, Num(-node.left.value), node.right)
    return Neg(node)


def add(a, b):
    if isinstance(b, Num) and b.value == 0:
        return a
    if isinstance(a, Num) and a.value == 0:
        return b
    if isinstance(b, Neg):
        return Bin("-", a, b.arg)
    if isinstance(b, Num) and b.value < 0:
        return Bin("-", a, Num(-b.value))
    return Bin("+", a, b)


def sub(a, b):
    if isinstance(b, Num) and b.value == 0:
        return a
    if isinstance(a, Num) and a.value == 0:
        return neg(b)
    return Bin("-", a, b)


def mul(a, b):
    if isinstance(a, Num) and a.value == 1:
        return b
    if isinstance(b, Num) and b.value == 1:
        return a
    return Bin("*", a, b)


def div(a, b):
    if isinstance(b, Num) and b.value == 1:
        return a
    return Bin("/", a, b)


@dataclass(frozen=True)
class Value:
    """A number together with the expression it came from (so Fusion gets the expression)."""

    value: float
    node: object

    @property
    def text(self) -> str:
        return to_text(self.node)

    def __neg__(self):
        return Value(-self.value, neg(self.node))

    def __add__(self, o: Value):
        return Value(self.value + o.value, add(self.node, o.node))

    def __sub__(self, o: Value):
        return Value(self.value - o.value, sub(self.node, o.node))

    def scale(self, k: float) -> Value:
        if k == 1:
            return self
        if k == -1:
            return -self
        if k < 0:
            return Value(self.value * k, neg(mul(self.node, Num(-k))))
        return Value(self.value * k, mul(self.node, Num(k)))

    @property
    def abs_text(self) -> str:
        """Text of |expression| for the current value (Fusion dimensions are never negative)."""
        return self.text if self.value >= 0 else to_text(neg(self.node))

    def half(self) -> Value:
        return Value(self.value / 2, div(self.node, Num(2)))


def const(v: float) -> Value:
    return Value(float(v), Num(float(v)))


def check_name(name: str) -> None:
    if not NAME_RE.match(name):
        raise JigError(
            "bad_param_name",
            f"parameter name {name!r} must start with a letter and use only letters, digits and _",
            param=name,
        )
    if name.lower() in RESERVED:
        raise JigError(
            "bad_param_name",
            f"parameter name {name!r} is a unit or function name in Fusion; pick another (e.g. {name}_1)",
            param=name,
        )
