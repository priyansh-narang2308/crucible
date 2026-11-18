"""Procedural, single-site source mutations restricted to given line ranges
(the reference patch's added lines). Discovery and holdout use disjoint operator sets
(crucible.holdout). Edits are column-exact; the rest of the file is untouched."""
from __future__ import annotations

import ast
from dataclasses import dataclass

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


def _replace(src_lines, lineno, col, old, new):
    line = src_lines[lineno - 1]
    idx = line.find(old, col)
    if idx < 0:
        return None
    out = list(src_lines)
    out[lineno - 1] = line[:idx] + new + line[idx + len(old):]
    return out


def _in(lines, node):
    return getattr(node, "lineno", -1) in lines


def mutants(source: str, lines: set[int], operators: set[str], prefix: str) -> list[Mutant]:
    tree = ast.parse(source)
    src = source.splitlines(keepends=True)
    out: list[Mutant] = []

    def emit(op, node, new_lines, desc):
        if new_lines is None:
            return
        text = "".join(new_lines)
        try:
            ast.parse(text)
        except SyntaxError:
            return
        if text != source:
            out.append(Mutant(f"{prefix}-{op}-{len(out):03d}", op, node.lineno, desc, text))

    for node in ast.walk(tree):
        if not _in(lines, node):
            continue
        if "relop_swap" in operators and isinstance(node, ast.Compare):
            for opn, right in zip(node.ops, node.comparators):
                if type(opn) in _RELOP:
                    old, new = _RELOP[type(opn)]
                    col = node.left.end_col_offset if node.left.end_lineno == node.lineno else 0
                    emit("relop_swap", node, _replace(src, node.lineno, col, old, new), f"{old} -> {new}")
        if "membership_invert" in operators and isinstance(node, ast.Compare):
            for opn in node.ops:
                if isinstance(opn, ast.NotIn):
                    emit("membership_invert", node, _replace(src, node.lineno, node.col_offset, " not in ", " in "), "not in -> in")
                elif isinstance(opn, ast.In):
                    emit("membership_invert", node, _replace(src, node.lineno, node.col_offset, " in ", " not in "), "in -> not in")
        if "arith_swap" in operators and isinstance(node, ast.BinOp) and type(node.op) in _ARITH:
            old, new = _ARITH[type(node.op)]
            col = node.left.end_col_offset if node.left.end_lineno == node.lineno else 0
            emit("arith_swap", node, _replace(src, node.lineno, col, f" {old} ", f" {new} "), f"{old} -> {new}")
        if "bool_negate" in operators and isinstance(node, ast.If) and node.test.lineno == node.lineno:
            seg = ast.get_source_segment(source, node.test)
            if seg and "\n" not in seg:
                emit("bool_negate", node, _replace(src, node.lineno, node.test.col_offset, seg, f"not ({seg})"),
                     f"if {seg} -> if not ({seg})")
        if "const_perturb" in operators and isinstance(node, ast.Constant) and node.lineno == node.end_lineno:
            seg = ast.get_source_segment(source, node)
            if isinstance(node.value, bool) or seg is None:
                continue
            if isinstance(node.value, int):
                emit("const_perturb", node, _replace(src, node.lineno, node.col_offset, seg, str(node.value + 1)),
                     f"{seg} -> {node.value + 1}")
            elif isinstance(node.value, str) and node.value[:1].isdigit():
                try:
                    from decimal import Decimal
                    d = Decimal(node.value)
                    bumped = str(d + Decimal(1).scaleb(d.as_tuple().exponent))
                    emit("const_perturb", node, _replace(src, node.lineno, node.col_offset, seg, repr(bumped)),
                         f"{seg} -> {bumped!r}")
                except Exception:
                    pass
        if "return_none" in operators and isinstance(node, ast.Return) and node.value is not None:
            seg = ast.get_source_segment(source, node)
            if seg and "\n" not in seg:
                emit("return_none", node, _replace(src, node.lineno, node.col_offset, seg, "return None"),
                     f"{seg} -> return None")
        if "raise_to_pass" in operators and isinstance(node, ast.Raise):
            seg = ast.get_source_segment(source, node)
            if seg and "\n" not in seg:
                emit("raise_to_pass", node, _replace(src, node.lineno, node.col_offset, seg, "return None"),
                     f"{seg} -> return None")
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
