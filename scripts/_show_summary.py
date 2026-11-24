import json, sys
s = json.load(open(sys.argv[1])); st = s["steps"]
for k in ("census", "split", "verify"):
    print(k, st.get(k))
t = st.get("twins")
if t:
    print("twins", t["by_class"])
    for x in t["items"]:
        if x["classification"] != "attributed":
            print("  ", x["twin_id"], x["target"], x["classification"], "other:", x["failing_other"][:4], "reg:", x["failing_regression"][:2])
m = st.get("mutants")
if m:
    print("mutants", {k: m[k] for k in ("generated", "valid", "killed", "killed_by_feature_tests", "mutation_score")})
    for x in m["survived"]:
        print("  SURVIVED", x["mutant_id"], x["line"], x["old"][:70], "->", x["new"][:70])
    for x in m["items"]:
        if x["result"] == "invalid":
            print("  INVALID", x["mutant_id"], x["why"])
for k in ("harbor_nop", "harbor_oracle"):
    if k in st:
        print(k, {a: st[k][a] for a in ("rewards", "errors", "pass", "seconds")})
