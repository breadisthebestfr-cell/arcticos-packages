"""Package repositories and the package index.

A repo is a folder of .frost files + .sig files + repo.index (+ .sig).
repo.index is plain text: one block per package, blocks separated by a blank
line, each block 'key = value' lines (the package's .FROSTINFO plus
'filename' and 'sha256').
A published index (scripts/publish.py) also gives each package its own
download address: 'location' and 'siglocation' (frost 0.2; GitHub keeps the
packages in several releases). The index is signed, and each package is
checked against its sha256 and its own signature, so where it comes from
doesn't matter for trust.
"""
import os
import shutil
import tempfile
import urllib.request

from . import pkg as pkgmod
from .util import (dep_satisfied, die, fullver_cmp, msg, ok, parse_dep,
                   read_kv, sha256_file, write_kv)


class Index:
    def __init__(self, text=""):
        self.entries = {}
        for block in text.split("\n\n"):
            kv = read_kv(block)
            if kv.get("name"):
                self.entries[kv["name"]] = kv

    @classmethod
    def load(cls, path):
        if not os.path.exists(path):
            return cls()
        with open(path) as f:
            return cls(f.read())

    def get(self, name):
        return self.entries.get(name)

    def provider(self, name):
        e = self.get(name)
        if e:
            return e
        for x in self.entries.values():
            if name in x.get("provides", "").split():
                return x
        return None

    def group(self, group):
        return sorted(n for n, e in self.entries.items() if group in e.get("groups", "").split())

    def text(self):
        return "\n".join(write_kv(self.entries[n]) for n in sorted(self.entries))


def fullver(e):
    return f"{e['version']}-{e['release']}"


# ---- Maintaining a local repo ------------------------------------------------
def repo_add(cfg, files):
    repo = cfg.get("repo", "local")
    os.makedirs(repo, exist_ok=True)
    trusted = cfg.get("keys", "trusted")
    for f in files:
        pkgmod.verify(f, trusted)
        p = pkgmod.PackageFile(f)
        for old in os.listdir(repo):  # drop other versions of the same package
            if old.endswith(".frost") and old != os.path.basename(f):
                if old.rsplit("-", 2)[0] == p.name:
                    os.unlink(os.path.join(repo, old))
                    if os.path.exists(os.path.join(repo, old + ".sig")):
                        os.unlink(os.path.join(repo, old + ".sig"))
        if os.path.abspath(os.path.dirname(f)) != os.path.abspath(repo):
            shutil.copy2(f, repo)
            shutil.copy2(f + ".sig", repo)
        ok(f"added {os.path.basename(f)}")
    rebuild_index(cfg)


def rebuild_index(cfg):
    repo = cfg.get("repo", "local")
    old = Index.load(os.path.join(repo, "repo.index"))
    idx = Index()
    for fn in sorted(os.listdir(repo)):
        if not fn.endswith(".frost"):
            continue
        path = os.path.join(repo, fn)
        sha = sha256_file(path)
        prev = next((e for e in old.entries.values()
                     if e.get("filename") == fn and e.get("sha256") == sha), None)
        info = prev or dict(pkgmod.PackageFile(path).info, filename=fn, sha256=sha)
        idx.entries[info["name"]] = info
    out = os.path.join(repo, "repo.index")
    with open(out + ".part", "w") as f:
        f.write(idx.text())
    os.replace(out + ".part", out)
    pkgmod.sign(out, cfg.get("keys", "signing"))
    ok(f"repo index: {len(idx.entries)} packages, signed")


# ---- Using a repo ----------------------------------------------------------------
def _fetch(url, dest):
    if url.startswith("file://"):
        src = url[len("file://"):]
        if not os.path.exists(src):
            die(f"not found: {src}")
        shutil.copy2(src, dest)
        return
    try:
        with urllib.request.urlopen(url, timeout=60) as r, open(dest, "wb") as f:
            shutil.copyfileobj(r, f)
    except OSError as e:
        die(f"download failed: {url}: {e}")


def sync(cfg):
    url = cfg.get("repo", "url").rstrip("/")
    os.makedirs(cfg.db, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cfg.db) as t:
        tmp = os.path.join(t, "repo.index")
        _fetch(f"{url}/repo.index", tmp)
        _fetch(f"{url}/repo.index.sig", tmp + ".sig")
        pkgmod.verify(tmp, cfg.get("keys", "trusted"))
        for n in ("repo.index", "repo.index.sig"):
            os.replace(os.path.join(t, n), os.path.join(cfg.db, n))
    idx = Index.load(os.path.join(cfg.db, "repo.index"))
    ok(f"package index synced: {len(idx.entries)} packages")
    return idx


def synced_index(cfg):
    p = os.path.join(cfg.db, "repo.index")
    if not os.path.exists(p):
        die("no package index yet: run 'frost sync' first")
    return Index.load(p)


def download(cfg, entry):
    """Get a package from the repo into the cache; returns its local path."""
    url = cfg.get("repo", "url").rstrip("/")
    cache = os.path.join(cfg.cache, "pkgs")
    os.makedirs(cache, exist_ok=True)
    dest = os.path.join(cache, entry["filename"])
    where = entry.get("location") or f"{url}/{entry['filename']}"
    sigwhere = entry.get("siglocation") or f"{where}.sig"
    if not (os.path.exists(dest) and sha256_file(dest) == entry["sha256"]):
        msg(f"getting {entry['filename']}")
        _fetch(where, dest + ".part")
        os.replace(dest + ".part", dest)
    _fetch(sigwhere, dest + ".sig")
    if sha256_file(dest) != entry["sha256"]:
        die(f"{entry['filename']}: checksum does not match the index")
    return dest


def resolve(index, db, targets):
    """Index entries to install for `targets`, dependencies first.

    Targets are always (re)installed; dependencies only when missing or
    too old. '@group' targets expand to the group's packages."""
    names = []
    for t in targets:
        if t.startswith("@"):
            g = index.group(t[1:])
            if not g:
                die(f"no package group {t}")
            names += g
        else:
            names.append(t)
    wanted = set(names)
    order, state = [], {}

    def visit(name, chain, op=None, want=None):
        inst = db.provider(name)
        if name not in wanted and inst and dep_satisfied(op, want, inst.info["version"]):
            return
        e = index.provider(name)
        if not e:
            die(f"{chain[-1]} needs {name}, but it is not in the package index" if chain
                else f"no package called {name} in the package index")
        if op and not dep_satisfied(op, want, e["version"]):
            die(f"{chain[-1]} needs {name}{op}{want}, but the repo has {fullver(e)}")
        if state.get(e["name"]) == "done":
            return
        if state.get(e["name"]) == "visiting":
            die("dependency cycle: " + " → ".join(chain + [e["name"]]))
        state[e["name"]] = "visiting"
        for d in e.get("depends", "").split():
            n, o, w = parse_dep(d)
            visit(n, chain + [e["name"]], o, w)
        state[e["name"]] = "done"
        order.append(e)

    for n in names:
        visit(n, [])
    return order


def outdated(index, db):
    return [(p, index.get(p.name)) for p in db.all()
            if index.get(p.name) and fullver_cmp(fullver(index.get(p.name)), p.fullver) > 0]
