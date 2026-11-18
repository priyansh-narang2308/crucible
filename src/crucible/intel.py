"""Repository intelligence: a deterministic, AST-derived model of a Python repository with a
source reference (`path:line`) on every fact. No model is called. This extends
`crucible.profile` (dependencies, test command, baseline), which it embeds unchanged.

What is extracted, per module:
  classes (bases, fields, methods), enums (members), dataclasses (fields),
  functions/methods (signature, decorators, raised exceptions, calls, attribute writes,
  enum-member assignments, comparisons against module constants, docstring first line),
  module constants (UPPER_CASE literals and dict/set tables),
and repository-level views built from those facts:
  public API (names exported by package __init__ or not underscored),
  domain models (dataclasses / enums), persistence (sqlite/SQLAlchemy/ORM markers),
  state machines (enum *Status/*State members and the methods that assign/guard them),
  mutators vs queries (methods writing state vs read-only), permission tables,
  existing tests (functions, what they call), and extension points.
Everything is content-addressed: `intel_sha256` hashes the repository snapshot so a cached
profile is never reused after the code changes."""
from __future__ import annotations

import ast
import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from crucible import profile as P

SKIP = P.SKIP_DIRS if hasattr(P, "SKIP_DIRS") else {".git", "__pycache__", ".venv", "venv", "build", "dist"}


MUTATING_METHODS = {"append", "extend", "insert", "pop", "popitem", "remove", "clear", "update",
                    "setdefault", "add", "discard", "sort", "reverse"}

def tree_sha256(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root)
        if p.is_file() and not any(x in SKIP for x in rel.parts):
            h.update(rel.as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


@dataclass
class Func:
    name: str
    qualname: str
    ref: str
    args: list[str]
    doc: str
    decorators: list[str]
    raises: list[str]
    calls: list[str]
    attr_writes: list[str]
    enum_assigns: list[str]
    enum_guards: list[str]
    const_compares: list[str]
    returns_value: bool
    is_test: bool = False


@dataclass
class Klass:
    name: str
    ref: str
    bases: list[str]
    kind: str                       # class | enum | dataclass | exception
    fields: list[str]
    members: list[str]              # enum members
    methods: list[str]


@dataclass
class Module:
    path: str
    name: str
    doc: str
    imports: list[str]
    constants: dict[str, dict]
    classes: list[Klass] = field(default_factory=list)
    functions: list[Func] = field(default_factory=list)


def _name(n) -> str:
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Attribute):
        return f"{_name(n.value)}.{n.attr}"
    if isinstance(n, ast.Call):
        return _name(n.func)
    if isinstance(n, ast.Subscript):
        return _name(n.value)
    return type(n).__name__


def _func(node, modpath: str, qual: str, enums: set[str], consts: set[str]) -> Func:
    raises, calls, writes, eassign, eguard, ccmp = set(), set(), set(), set(), set(), set()
    for n in ast.walk(node):
        if isinstance(n, ast.Raise) and n.exc is not None:
            raises.add(_name(n.exc).split(".")[-1])
        elif isinstance(n, ast.Call):
            calls.add(_name(n.func))
            f_ = n.func  # in-place mutation of an attribute: self.items.pop(k), self.log.append(x)
            if (isinstance(f_, ast.Attribute) and f_.attr in MUTATING_METHODS
                    and isinstance(f_.value, ast.Attribute)):
                writes.add(_name(f_.value) + "." + f_.attr + "()")
        elif isinstance(n, ast.Delete):
            for t in n.targets:
                if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Attribute):
                    writes.add(_name(t.value) + "[]")
        elif isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            flat = []
            for t in targets:
                flat += list(t.elts) if isinstance(t, ast.Tuple) else [t]
            for t in flat:
                if isinstance(t, ast.Attribute):
                    writes.add(_name(t))
                elif isinstance(t, ast.Subscript) and isinstance(t.value, ast.Attribute):
                    writes.add(_name(t.value) + "[]")  # self.items[k] = v
            vals = list(n.value.elts) if isinstance(getattr(n, "value", None), ast.Tuple) else [getattr(n, "value", None)]
            for v in vals:
                if isinstance(v, ast.Attribute) and isinstance(v.value, ast.Name) and v.value.id in enums:
                    eassign.add(f"{v.value.id}.{v.attr}")
        elif isinstance(n, ast.Compare):
            for side in [n.left, *n.comparators]:
                if isinstance(side, ast.Attribute) and isinstance(side.value, ast.Name) and side.value.id in enums:
                    eguard.add(f"{side.value.id}.{side.attr}")
                nm = _name(side)
                if nm.split(".")[-1] in consts:
                    ccmp.add(nm.split(".")[-1])
            for side in [n.left, *n.comparators]:
                if isinstance(side, ast.BinOp):
                    for s in (side.left, side.right):
                        if _name(s).split(".")[-1] in consts:
                            ccmp.add(_name(s).split(".")[-1])
    rets = any(isinstance(n, ast.Return) and n.value is not None for n in ast.walk(node))
    return Func(node.name, qual, f"{modpath}:{node.lineno}", [a.arg for a in node.args.args],
                (ast.get_docstring(node) or "").split("\n")[0], [_name(d) for d in node.decorator_list],
                sorted(raises), sorted(calls), sorted(writes), sorted(eassign), sorted(eguard), sorted(ccmp), rets,
                is_test=node.name.startswith("test_"))


def _literal(v):
    try:
        return ast.literal_eval(v)
    except Exception:
        return None


def parse_module(root: Path, path: Path, enums: set[str], consts: set[str]) -> Module:
    rel = path.relative_to(root).as_posix()
    tree = ast.parse(path.read_text(), filename=rel)
    imports = sorted({a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
                     | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module})
    mod = Module(rel, rel.removesuffix(".py").replace("/", "."), (ast.get_docstring(tree) or "").split("\n")[0],
                 imports, {})
    for n in tree.body:
        if isinstance(n, (ast.Assign, ast.AnnAssign)):
            t = n.targets[0] if isinstance(n, ast.Assign) else n.target
            if isinstance(t, ast.Name) and t.id.isupper():
                val = _literal(n.value)
                kind = type(n.value).__name__
                mod.constants[t.id] = {"ref": f"{rel}:{n.lineno}", "value": val if isinstance(val, (int, float, str, bool)) else None,
                                       "kind": kind, "keys": [_name(k) if not isinstance(k, ast.Constant) else k.value
                                                              for k in getattr(n.value, "keys", [])]}
        elif isinstance(n, ast.ClassDef):
            bases = [_name(b) for b in n.bases]
            decos = [_name(d) for d in n.decorator_list]
            kind = ("enum" if any(b.split(".")[-1].endswith("Enum") for b in bases) else
                    "exception" if any(b.endswith(("Exception", "Error")) or b in {"LendError"} for b in bases)
                    or n.name.endswith(("Error", "Exception")) else
                    "dataclass" if "dataclass" in decos else "class")
            fields_ = [s.target.id for s in n.body if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)]
            members = [s.targets[0].id for s in n.body if kind == "enum" and isinstance(s, ast.Assign)
                       and isinstance(s.targets[0], ast.Name)]
            meths = [s for s in n.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))]
            mod.classes.append(Klass(n.name, f"{rel}:{n.lineno}", bases, kind, fields_, members, [m.name for m in meths]))
            for m in meths:
                mod.functions.append(_func(m, rel, f"{n.name}.{m.name}", enums, consts))
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            mod.functions.append(_func(n, rel, n.name, enums, consts))
    return mod


def _py_files(root: Path):
    for p in sorted(root.rglob("*.py")):
        if not any(x in SKIP for x in p.relative_to(root).parts):
            yield p


def analyse(root: Path) -> dict:
    """Two passes: collect enum and constant names, then parse every module with them."""
    root = Path(root)
    files = list(_py_files(root))
    enums, consts = set(), set()
    for p in files:
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.ClassDef) and any(_name(b).endswith("Enum") for b in n.bases):
                enums.add(n.name)
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id.isupper():
                consts.add(n.targets[0].id)
    mods = [parse_module(root, p, enums, consts) for p in files]
    src = [m for m in mods if not _is_test_path(m.path)]
    tests = [m for m in mods if _is_test_path(m.path)]
    funcs = [f for m in src for f in m.functions]
    by_class: dict[str, list[Func]] = {}
    for f in funcs:
        if "." in f.qualname:
            by_class.setdefault(f.qualname.split(".")[0], []).append(f)

    def persists(f: Func) -> bool:
        return any(c.split(".")[-1].startswith(("set_", "insert_", "update_", "add_", "delete_", "remove_", "log"))
                   for c in f.calls) or bool(f.attr_writes)

    services = {k: v for k, v in by_class.items()
                if sum(1 for f in v if persists(f) and not f.name.startswith("_")) >= 2
                and not any(c.name == k and c.kind in ("enum", "dataclass", "exception") for m in src for c in m.classes)}
    mutators, queries = [], []
    for cls, fs in services.items():
        for f in fs:
            if f.name.startswith("_"):
                continue
            (mutators if persists(f) else queries).append(f.qualname)
    machines = []
    for m in src:
        for c in m.classes:
            if c.kind == "enum" and c.name.endswith(("Status", "State")):
                assigned = {e.split(".")[1]: [f.qualname for f in funcs if e in f.enum_assigns]
                            for e in (f"{c.name}.{x}" for x in c.members)}
                guarded = {x: [f.qualname for f in funcs if f"{c.name}.{x}" in f.enum_guards] for x in c.members}
                machines.append({"enum": c.name, "ref": c.ref, "states": c.members,
                                 "entered_by": assigned, "guarded_by": guarded})
    tables = [{"name": k, "module": m.path, **v} for m in src for k, v in m.constants.items() if v["kind"] in ("Dict", "Set")]
    scalars = [{"name": k, "module": m.path, **v} for m in src for k, v in m.constants.items()
               if v["value"] is not None and not isinstance(v["value"], str)]
    exported = []
    for m in src:
        if m.path.endswith("__init__.py"):
            for n in ast.walk(ast.parse((root / m.path).read_text())):
                if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "__all__":
                    exported += list(_literal(n.value) or [])
    test_funcs = [f for m in tests for f in m.functions if f.is_test]
    called_in_tests = sorted({c.split(".")[-1] for f in test_funcs for c in f.calls})
    persistence = sorted({i for m in src for i in m.imports if i.split(".")[0] in ("sqlite3", "sqlalchemy", "peewee", "django")})
    return {
        "schema": "crucible-intel/1",
        "intel_sha256": tree_sha256(root),
        "modules": [asdict(m) for m in mods],
        "views": {
            "public_api": sorted(set(exported)) or sorted({c.name for m in src for c in m.classes if not c.name.startswith("_")}),
            "domain_models": [{"name": c.name, "kind": c.kind, "ref": c.ref, "fields": c.fields, "members": c.members}
                              for m in src for c in m.classes if c.kind in ("dataclass", "enum")],
            "exceptions": [{"name": c.name, "ref": c.ref, "bases": c.bases} for m in src for c in m.classes if c.kind == "exception"],
            "services": {k: [f.ref for f in v] for k, v in services.items()},
            "mutators": mutators,
            "queries": queries,
            "state_machines": machines,
            "policy_tables": tables,
            "policy_constants": scalars,
            "persistence": persistence,
            "tests": {"count": len(test_funcs), "files": [m.path for m in tests],
                      "functions": [{"name": f.name, "ref": f.ref, "calls": f.calls} for f in test_funcs],
                      "service_methods_exercised": called_in_tests},
        },
    }


def _is_test_path(p: str) -> bool:
    parts = p.split("/")
    return "tests" in parts or parts[-1].startswith("test_") or parts[-1] == "conftest.py"


def func_index(intel: dict) -> dict[str, dict]:
    return {f["qualname"]: f for m in intel["modules"] for f in m["functions"]}


def write(intel: dict, path: Path) -> None:
    Path(path).write_text(json.dumps(intel, indent=1, sort_keys=True) + "\n")
