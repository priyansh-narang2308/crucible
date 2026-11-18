"""Procedural, single-site source mutations restricted to given line ranges
(the reference patch's added lines). Discovery and holdout use disjoint operator sets
(crucible.holdout). Edits are offset-exact (UTF-8 aware); the rest of the file is untouched.
Identical mutant sources are emitted once."""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

_RELOP = {ast.GtE: (">=", ">"), ast.Gt: (">", ">="), ast.LtE: ("<=", "<"), ast.Lt: ("<", "<="),
          ast.Eq: ("==", "!="), ast.NotEq: ("!=", "==")}
_ARITH = {ast.Add: ("+", "-"), ast.Sub: ("-", "+"), ast.Mult: ("*", "/"), ast.Div: ("/", "*")}


@dataclass
class Mutant:
    mutant_id: str
    operator: str
    line: int
    description: str
    source: str


class _Src:
    """Maps ast (1-based line, UTF-8 *byte* column) positions to str offsets, so edits are exact
    for non-ASCII source too."""

    def __init__(self, source: str):
        self.source = source
        self.lines = source.splitlines(keepends=True)
        self.starts, acc = [], 0
        for ln in self.lines:
            self.starts.append(acc)
            acc += len(ln)

    def off(self, lineno: int, byte_col: int) -> int:
        line = self.lines[lineno - 1]
        return self.starts[lineno - 1] + len(line.encode("utf-8")[:byte_col].decode("utf-8", "strict"))

    def span(self, node) -> tuple[int, int]:
        return self.off(node.lineno, node.col_offset), self.off(node.end_lineno, node.end_col_offset)

    def splice(self, a: int, b: int, new: str) -> str:
        return self.source[:a] + new + self.source[b:]


_OPCHARS = "<>=!"


def _find_op(gap: str, op: str) -> int | None:
    """Index of operator token `op` in the text between two operands (ignores brackets and
    whitespace; rejects partial matches like '<' inside '<=')."""
    if op.isalpha() or " " in op:
        m = re.search(r"(?<![\w])" + r"\s+".join(map(re.escape, op.split())) + r"(?![\w])", gap)
    elif op in ("+", "-", "*", "/"):
        m = re.search(r"(?<![*/+\-=])" + re.escape(op) + r"(?![*/=])", gap)
    else:
        m = re.search(r"(?<![" + _OPCHARS + r"])" + re.escape(op) + r"(?![" + _OPCHARS + r"])", gap)
    return None if m is None else m.start()


def _in(lines, node):
    return getattr(node, "lineno", -1) in lines


def mutants(source: str, lines: set[int], operators: set[str], prefix: str) -> list[Mutant]:
    tree = ast.parse(source)
    S = _Src(source)
    out: list[Mutant] = []
    seen: set[str] = set()

    def emit(op, node, text, desc):
        if text is None or text == source or text in seen:
            return
        try:
            ast.parse(text)
        except SyntaxError:
            return
        seen.add(text)
        out.append(Mutant(f"{prefix}-{op}-{len(out):03d}", op, node.lineno, desc, text))

    def swap_between(left, right, old, new):
        a, b = S.off(left.end_lineno, left.end_col_offset), S.off(right.lineno, right.col_offset)
        i = _find_op(source[a:b], old)
        if i is None:
            return None
        m = re.match(r"\s+".join(map(re.escape, old.split())), source[a + i:b])
        return S.splice(a + i, a + i + m.end(), new)

    def replace_node(node, new):
        a, b = S.span(node)
        return S.splice(a, b, new)

    for node in ast.walk(tree):
        if not _in(lines, node):
            continue
        if isinstance(node, ast.Compare):
            operands = [node.left, *node.comparators]
            for i, opn in enumerate(node.ops):
                l, r = operands[i], operands[i + 1]
                if "relop_swap" in operators and type(opn) in _RELOP:
                    old, new = _RELOP[type(opn)]
                    emit("relop_swap", node, swap_between(l, r, old, new), f"{old} -> {new} (operator {i + 1})")
                if "membership_invert" in operators and isinstance(opn, ast.NotIn):
                    emit("membership_invert", node, swap_between(l, r, "not in", "in"), "not in -> in")
                elif "membership_invert" in operators and isinstance(opn, ast.In):
                    emit("membership_invert", node, swap_between(l, r, "in", "not in"), "in -> not in")
        if "arith_swap" in operators and isinstance(node, ast.BinOp) and type(node.op) in _ARITH:
            old, new = _ARITH[type(node.op)]
            emit("arith_swap", node, swap_between(node.left, node.right, old, new), f"{old} -> {new}")
        if "bool_negate" in operators and isinstance(node, ast.If):
            seg = ast.get_source_segment(source, node.test)
            if seg:
                emit("bool_negate", node, replace_node(node.test, f"not ({seg})"), f"if {seg} -> if not ({seg})")
        if "const_perturb" in operators and isinstance(node, ast.Constant):
            seg = ast.get_source_segment(source, node)
            if isinstance(node.value, bool) or seg is None:
                continue
            if isinstance(node.value, int):
                emit("const_perturb", node, replace_node(node, str(node.value + 1)), f"{seg} -> {node.value + 1}")
            elif isinstance(node.value, str) and node.value[:1].isdigit():
                try:
                    d = Decimal(node.value)
                    bumped = str(d + Decimal(1).scaleb(d.as_tuple().exponent))
                except (InvalidOperation, TypeError, ValueError):
                    continue
                emit("const_perturb", node, replace_node(node, repr(bumped)), f"{seg} -> {bumped!r}")
        if "return_none" in operators and isinstance(node, ast.Return) and node.value is not None:
            seg = ast.get_source_segment(source, node)
            emit("return_none", node, replace_node(node, "return None"), f"{seg} -> return None")
        if "raise_to_pass" in operators and isinstance(node, ast.Raise):
            seg = ast.get_source_segment(source, node)
            emit("raise_to_pass", node, replace_node(node, "return None"), f"{seg} -> return None")
    return out


def added_lines(old: str, new: str) -> set[int]:
    """1-based line numbers in `new` that are not present in `old` (difflib)."""
    import difflib
    sm = difflib.SequenceMatcher(a=old.splitlines(), b=new.splitlines(), autojunk=False)
    out = set()
    for tag, _, _, j1, j2 in sm.get_opcodes():
        if tag in ("insert", "replace"):
            out.update(range(j1 + 1, j2 + 1))
    return out
