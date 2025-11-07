"""Minimal structural Verilog parser tailored for SCOAP tooling.

This module implements a very small tokenizer and recursive-descent parser that
understands the subset of Verilog needed by the test fixtures:

* Module headers with port directions (`input`, `output`, `inout`)
* Net declarations for wires
* Continuous assignments of the form ``assign a = b;``
* Primitive instantiations such as ``nor2s3 U1 ( .DIN1(a), .DIN2(b), .Q(y) );``

Behavioural constructs (`always`, `initial`, `case`, ...) are ignored and will
raise parse errors. The parser is intentionally strict to surface malformed
input early.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, auto
from typing import Iterable, Iterator, List, Optional, Sequence, Tuple

__all__ = ["ParseError", "Netlist", "parse_verilog"]


class ParseError(RuntimeError):
    """Raised when the Verilog parser encounters malformed input."""


@dataclass(frozen=True)
class Netlist:
    """Representation of a structural module."""

    module_name: str
    inputs: set[str]
    outputs: set[str]
    wires: set[str]
    assigns: list[Tuple[str, str]]
    instances: list[Tuple[str, str, dict[str, str]]]


class _TokenKind(Enum):
    IDENT = auto()
    NUMBER = auto()
    SYMBOL = auto()
    STRING = auto()
    KEYWORD = auto()
    EOF = auto()


KEYWORDS = {
    "module",
    "endmodule",
    "input",
    "output",
    "inout",
    "wire",
    "assign",
    "always",
    "initial",
    "begin",
    "end",
}


_SYMBOL_PATTERN = re.compile(r"[(){};,.\[\]=@]")
_IDENT_PATTERN = re.compile(r"[A-Za-z_][A-Za-z_0-9$]*")
_NUMBER_PATTERN = re.compile(r"[0-9']+[A-Za-z0-9_]*")
_SKIP_PATTERN = re.compile(r"\s+")
_LINE_COMMENT = re.compile(r"//.*?(?=\n|$)")
_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)


@dataclass
class _Token:
    kind: _TokenKind
    value: str
    line: int
    column: int

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"Token({self.kind}, {self.value!r}, {self.line}:{self.column})"


def _strip_comments(source: str) -> str:
    source = _LINE_COMMENT.sub("", source)
    source = _BLOCK_COMMENT.sub("", source)
    return source


def _tokenize(source: str) -> Iterator[_Token]:
    """Generate tokens from the Verilog source."""
    source = _strip_comments(source)
    idx = 0
    line = 1
    col = 1
    length = len(source)

    def advance(chars: int) -> None:
        nonlocal idx, line, col
        snippet = source[idx : idx + chars]
        idx += chars
        line += snippet.count("\n")
        if "\n" in snippet:
            col = len(snippet.rsplit("\n", 1)[-1]) + 1
        else:
            col += chars

    while idx < length:
        # Skip whitespace
        ws = _SKIP_PATTERN.match(source, idx)
        if ws:
            advance(ws.end() - idx)
            continue

        start_line, start_col = line, col
        char = source[idx]

        if char == "\\":
            end = idx + 1
            while end < length and not source[end].isspace():
                end += 1
            value = source[idx:end]
            advance(end - idx)
            yield _Token(_TokenKind.IDENT, value, start_line, start_col)
            continue

        # Symbols
        if _SYMBOL_PATTERN.match(source, idx):
            advance(1)
            yield _Token(_TokenKind.SYMBOL, char, start_line, start_col)
            continue

        # Identifiers / keywords
        ident = _IDENT_PATTERN.match(source, idx)
        if ident:
            value = ident.group()
            advance(len(value))
            kind = _TokenKind.KEYWORD if value in KEYWORDS else _TokenKind.IDENT
            yield _Token(kind, value, start_line, start_col)
            continue

        # Numbers (for bus indices, etc.)
        number = _NUMBER_PATTERN.match(source, idx)
        if number:
            value = number.group()
            advance(len(value))
            yield _Token(_TokenKind.NUMBER, value, start_line, start_col)
            continue

        raise ParseError(f"Unexpected character {char!r} at {start_line}:{start_col}")

    yield _Token(_TokenKind.EOF, "", line, col)


class _TokenStream:
    """Helper around the token iterator with lookahead support."""

    def __init__(self, tokens: Iterable[_Token]):
        self._tokens = iter(tokens)
        self._buffer: List[_Token] = []

    def _ensure(self, n: int) -> None:
        while len(self._buffer) < n:
            self._buffer.append(next(self._tokens))

    def peek(self, n: int = 1) -> _Token:
        self._ensure(n)
        return self._buffer[n - 1]

    def pop(self) -> _Token:
        self._ensure(1)
        return self._buffer.pop(0)

    def expect(self, kinds: Sequence[_TokenKind], value: Optional[str] = None) -> _Token:
        token = self.pop()
        if token.kind not in kinds or (value is not None and token.value != value):
            expected = value if value is not None else "/".join(k.name for k in kinds)
            raise ParseError(f"Expected {expected}, found {token.value!r} at {token.line}:{token.column}")
        return token


def parse_verilog(source: str) -> Netlist:
    """Parse the supplied Verilog snippet into a :class:`Netlist`."""

    stream = _TokenStream(_tokenize(source))

    module_tok = stream.expect((_TokenKind.KEYWORD,), "module")
    module_name_tok = stream.expect((_TokenKind.IDENT,))
    module_name = module_name_tok.value

    stream.expect((_TokenKind.SYMBOL,), "(")
    ports = _parse_port_list(stream)
    stream.expect((_TokenKind.SYMBOL,), ";")

    inputs: set[str] = set()
    outputs: set[str] = set()
    wires: set[str] = set()
    assigns: list[Tuple[str, str]] = []
    instances: list[Tuple[str, str, dict[str, str]]] = []

    while True:
        token = stream.peek()
        if token.kind == _TokenKind.KEYWORD and token.value == "endmodule":
            stream.pop()
            break
        if token.kind == _TokenKind.KEYWORD and token.value in {"input", "output", "inout"}:
            direction = stream.pop().value
            decl_names = _parse_name_list(stream)
            stream.expect((_TokenKind.SYMBOL,), ";")
            for name in decl_names:
                if direction == "input":
                    inputs.add(name)
                elif direction == "output":
                    outputs.add(name)
                else:
                    # inout treated as both
                    inputs.add(name)
                    outputs.add(name)
            continue
        if token.kind == _TokenKind.KEYWORD and token.value == "wire":
            stream.pop()
            wires.update(_parse_name_list(stream))
            stream.expect((_TokenKind.SYMBOL,), ";")
            continue
        if token.kind == _TokenKind.KEYWORD and token.value == "assign":
            stream.pop()
            lhs = _require_identifier(stream.pop())
            stream.expect((_TokenKind.SYMBOL,), "=")
            rhs_token = stream.pop()
            rhs = _require_signal_reference(rhs_token)
            stream.expect((_TokenKind.SYMBOL,), ";")
            assigns.append((lhs, rhs))
            continue
        if token.kind == _TokenKind.KEYWORD and token.value in {"always", "initial"}:
            stream.pop()
            _skip_behavioral_block(stream)
            continue
        if token.kind in {_TokenKind.IDENT}:
            instances.append(_parse_instance(stream))
            continue
        raise ParseError(f"Unexpected token {token.value!r} at {token.line}:{token.column}")

    if stream.peek().kind != _TokenKind.EOF:
        token = stream.pop()
        raise ParseError(f"Trailing tokens after endmodule starting at {token.line}:{token.column}")

    inputs.update(ports.inputs)
    outputs.update(ports.outputs)
    return Netlist(
        module_name=module_name,
        inputs=inputs,
        outputs=outputs,
        wires=wires,
        assigns=assigns,
        instances=instances,
    )


@dataclass
class _PortDecl:
    names: set[str]
    inputs: set[str]
    outputs: set[str]


def _parse_port_list(stream: _TokenStream) -> _PortDecl:
    names: set[str] = set()
    inputs: set[str] = set()
    outputs: set[str] = set()
    expect_port = True
    while True:
        token = stream.peek()
        if token.kind == _TokenKind.SYMBOL and token.value == ")":
            stream.pop()
            break
        if not expect_port:
            stream.expect((_TokenKind.SYMBOL,), ",")
        current = stream.pop()
        if current.kind == _TokenKind.KEYWORD and current.value in {"input", "output", "inout"}:
            name_token = stream.pop()
            name = _require_identifier(name_token)
            names.add(name)
            if current.value == "input":
                inputs.add(name)
            elif current.value == "output":
                outputs.add(name)
            else:
                inputs.add(name)
                outputs.add(name)
        else:
            name = _require_identifier(current)
            names.add(name)
        expect_port = False
        next_token = stream.peek()
        if next_token.kind == _TokenKind.SYMBOL and next_token.value == ",":
            continue
        elif next_token.kind == _TokenKind.SYMBOL and next_token.value == ")":
            continue
        else:
            raise ParseError(f"Unexpected token {next_token.value!r} in port list at {next_token.line}:{next_token.column}")
    return _PortDecl(names, inputs, outputs)


def _parse_name_list(stream: _TokenStream) -> list[str]:
    names: list[str] = []
    while True:
        token = stream.pop()
        names.append(_require_identifier(token))
        next_token = stream.peek()
        if next_token.kind == _TokenKind.SYMBOL and next_token.value == ",":
            stream.pop()
            continue
        return names


def _parse_instance(stream: _TokenStream) -> Tuple[str, str, dict[str, str]]:
    primitive_token = stream.pop()
    prim_name = _require_identifier(primitive_token)
    instance_token = stream.pop()
    instance_name = _require_identifier(instance_token)
    stream.expect((_TokenKind.SYMBOL,), "(")
    connections = _parse_named_port_connections(stream)
    stream.expect((_TokenKind.SYMBOL,), ";")
    return (prim_name, instance_name, connections)


def _parse_named_port_connections(stream: _TokenStream) -> dict[str, str]:
    connections: dict[str, str] = {}
    expect_port = True
    while True:
        token = stream.peek()
        if token.kind == _TokenKind.SYMBOL and token.value == ")":
            stream.pop()
            break
        if not expect_port:
            stream.expect((_TokenKind.SYMBOL,), ",")
        stream.expect((_TokenKind.SYMBOL,), ".")
        port_name = _require_identifier(stream.pop())
        stream.expect((_TokenKind.SYMBOL,), "(")
        net_token = stream.pop()
        net_name = _require_signal_reference(net_token)
        stream.expect((_TokenKind.SYMBOL,), ")")
        connections[f".{port_name}"] = net_name
        expect_port = False
        next_token = stream.peek()
        if next_token.kind == _TokenKind.SYMBOL and next_token.value == ",":
            expect_port = False
            continue
        elif next_token.kind == _TokenKind.SYMBOL and next_token.value == ")":
            continue
    return connections


def _skip_behavioral_block(stream: _TokenStream) -> None:
    """Skip tokens belonging to a behavioural block (always/initial)."""
    depth = 0
    while True:
        token = stream.pop()
        if token.kind == _TokenKind.EOF:
            raise ParseError("Unexpected end of file while skipping behavioural block")
        if token.kind == _TokenKind.KEYWORD:
            if token.value == "begin":
                depth += 1
                continue
            if token.value == "end":
                if depth == 0:
                    break
                depth -= 1
                if depth == 0:
                    break
                continue
        if token.kind == _TokenKind.SYMBOL and token.value == ";" and depth == 0:
            break
    # Consume optional trailing semicolon
    next_token = stream.peek()
    if next_token.kind == _TokenKind.SYMBOL and next_token.value == ";":
        stream.pop()


def _require_identifier(token: _Token) -> str:
    if token.kind != _TokenKind.IDENT:
        raise ParseError(f"Expected identifier, found {token.value!r} at {token.line}:{token.column}")
    if token.value in KEYWORDS:
        raise ParseError(f"Unexpected keyword {token.value!r} where identifier expected at {token.line}:{token.column}")
    return token.value


def _require_signal_reference(token: _Token) -> str:
    if token.kind in {_TokenKind.IDENT, _TokenKind.NUMBER}:
        if token.kind == _TokenKind.IDENT and token.value in KEYWORDS:
            raise ParseError(
                f"Unexpected keyword {token.value!r} where signal reference expected at {token.line}:{token.column}"
            )
        return token.value
    raise ParseError(f"Expected signal reference, found {token.value!r} at {token.line}:{token.column}")
