import hashlib, json, os, stat, sys
def walk(root):
    out = {}
    if not os.path.exists(root):
        return None
    for dp, dns, fns in os.walk(root):
        for n in sorted(dns + fns):
            p = os.path.join(dp, n); rel = os.path.relpath(p, root)
            st = os.lstat(p)
            e = {"mode": oct(st.st_mode & 0o7777), "type": "symlink" if stat.S_ISLNK(st.st_mode) else ("dir" if stat.S_ISDIR(st.st_mode) else "file")}
            if e["type"] == "symlink": e["target"] = os.readlink(p)
            elif e["type"] == "file":
                e["size"] = st.st_size; e["sha256"] = hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
            out[rel] = e
    return out
print(json.dumps({"app": walk("/app"), "logs_artifacts": walk("/logs/artifacts"), "tests_dir": sorted(os.listdir("/tests"))}, indent=1))
