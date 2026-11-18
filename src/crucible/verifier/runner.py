"""UNTRUSTED scenario runner.

Runs as an unprivileged user (nobody) inside the verifier container, in the same
process as candidate code. It is treated as compromised by design: it never
receives expected values, only scenario *inputs*. It writes one JSON line per
scenario to OUT. The trusted judge (root) decides pass/fail.

Usage: python -I runner.py SCENARIOS_JSON WORK_DIR OUT_JSONL
"""
import importlib
import json
import os
import sys
from decimal import Decimal


def _decode(v, env):
    if isinstance(v, dict):
        if set(v) == {"$decimal"}:
            return Decimal(v["$decimal"])
        if set(v) == {"$var"}:
            return env[v["$var"]]
        return {k: _decode(x, env) for k, x in v.items()}
    if isinstance(v, list):
        return [_decode(x, env) for x in v]
    return v


def _encode(v, depth=0):
    try:
        if depth > 20:
            return {"$unencodable": "depth"}
        if v is None or isinstance(v, (bool, int, str)):
            return v
        if isinstance(v, float):
            return {"$float": repr(v)}
        if isinstance(v, Decimal):
            return {"$decimal": str(v)}
        if isinstance(v, (list, tuple)):
            return [_encode(x, depth + 1) for x in v]
        if isinstance(v, dict) and all(isinstance(k, str) for k in v):
            return {k: _encode(x, depth + 1) for k, x in v.items()}
        return {"$repr": repr(v)[:300], "$type": type(v).__qualname__}
    except BaseException as e:  # candidate __repr__ etc. may raise
        return {"$unencodable": type(e).__name__}


def _exc(e):
    names = []
    for c in type(e).__mro__:
        names.append(f"{c.__module__}.{c.__qualname__}")
    return {"exc": names}


def _resolve(target, env):
    if target.startswith("$"):
        var, _, attr = target[1:].partition(".")
        obj = env[var]
        for part in filter(None, attr.split(".")):
            obj = getattr(obj, part)
        return obj
    mod, _, attr = target.partition(":")
    obj = importlib.import_module(mod)
    for part in filter(None, attr.split(".")):
        obj = getattr(obj, part)
    return obj


def run_scenario(sc):
    env, obs = {}, {}
    for i, step in enumerate(sc["steps"]):
        key = step.get("observe")
        try:
            fn = _resolve(step["call"], env)
            res = fn(*_decode(step.get("args", []), env), **_decode(step.get("kwargs", {}), env))
        except BaseException as e:  # includes SystemExit from candidate code
            if key:
                obs[key] = _exc(e)
                continue
            obs["__aborted__"] = {"step": i, **_exc(e)}
            break
        if step.get("bind"):
            env[step["bind"]] = res
        if key:
            obs[key] = {"value": _encode(res)}
    return obs


def main():
    scen_path, work, out_path = sys.argv[1:4]
    roots = sys.argv[4].split(",") if len(sys.argv) > 4 else ["."]
    for root in roots:  # APPEND: candidate files cannot shadow stdlib or site-packages
        sys.path.append(os.path.normpath(os.path.join(work, root)))
    with open(scen_path) as f:
        scenarios = json.load(f)["scenarios"]
    with open(out_path, "a") as out:
        for sc in scenarios:
            out.write(json.dumps({"id": sc["id"], "obs": run_scenario(sc)}) + "\n")
            out.flush()


if __name__ == "__main__":
    main()
