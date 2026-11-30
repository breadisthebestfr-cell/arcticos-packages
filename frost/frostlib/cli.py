"""frost command line."""
import argparse
import os
import socket
import subprocess
import sys

from . import VERSION
from . import build as buildmod
from . import pkg as pkgmod
from . import repo as repomod
from . import snapshots as snapmod
from . import transaction as tx
from .config import Config
from .db import Database
from .recipe import find_recipe
from .util import FrostError, ask_yes_no, die, human_size, msg, ok, warn


def _need_root(cfg, what):
    if os.geteuid() != 0 and cfg.root == "/":
        die(f"'{what}' changes the system: run it as root")


# ---- Commands ---------------------------------------------------------------
def cmd_build(cfg, a):
    recipes_dir = cfg.get("build", "recipes")
    out = []
    for r in a.recipes:
        rec = find_recipe(r, recipes_dir)
        out.append(buildmod.build(cfg, rec, check=a.check, sign=not a.no_sign,
                                  verbose=a.verbose))
    if a.add:
        repomod.repo_add(cfg, out)
    if a.install:
        _need_root(cfg, "build --install")
        tx.install(cfg, [pkgmod.PackageFile(p) for p in out], adopt=a.adopt,
                   assume_yes=True, nodeps=a.nodeps)


def cmd_install(cfg, a):
    _need_root(cfg, "install")
    db = Database(cfg)
    files = [t for t in a.targets if t.endswith(".frost") and os.path.isfile(t)]
    names = [t for t in a.targets if t not in files]
    pkgfiles, reasons = [pkgmod.PackageFile(f) for f in files], {}
    if names:
        index = repomod.synced_index(cfg)
        plan = repomod.resolve(index, db, names)
        wanted = {n for n in names if not n.startswith("@")} | \
            {n for g in names if g.startswith("@") for n in index.group(g[1:])}
        for e in plan:
            reasons[e["name"]] = "explicit" if e["name"] in wanted else "dependency"
        msg("packages: " + " ".join(f"{e['name']}-{repomod.fullver(e)}" for e in plan))
        extra = [e for e in plan if reasons[e["name"]] == "dependency"]
        if extra and not ask_yes_no(f"Install {len(plan)} packages "
                                    f"({len(extra)} needed as dependencies)?", a.yes):
            die("cancelled, nothing was changed")
        pkgfiles += [pkgmod.PackageFile(repomod.download(cfg, e)) for e in plan]
    if a.asdeps:
        reasons = {p.name: "dependency" for p in pkgfiles}
    tx.install(cfg, pkgfiles, reasons, adopt=a.adopt, assume_yes=a.yes, nodeps=a.nodeps)


def cmd_remove(cfg, a):
    _need_root(cfg, "remove")
    tx.remove(cfg, a.names, cascade=a.cascade, assume_yes=a.yes)


def cmd_autoremove(cfg, a):
    _need_root(cfg, "autoremove")
    db = Database(cfg)
    orphans = set()
    while True:
        new = {p.name for p in db.all()
               if p.info.get("reason") == "dependency" and p.name not in orphans
               and not tx.reverse_deps(db, orphans | {p.name}).keys() - orphans}
        if not new:
            break
        orphans |= new
    if not orphans:
        ok("no orphaned dependencies")
        return
    tx.remove(cfg, sorted(orphans), cascade=False, assume_yes=a.yes)


def cmd_sync(cfg, a):
    repomod.sync(cfg)


def cmd_update(cfg, a):
    _need_root(cfg, "update")
    index = repomod.sync(cfg)
    db = Database(cfg)
    old = repomod.outdated(index, db)
    if not old:
        ok("everything is up to date")
        return
    for p, e in old:
        print(f"  {p.name:28} {p.fullver} → {repomod.fullver(e)}")
    plan = repomod.resolve(index, db, [p.name for p, _ in old])
    if not ask_yes_no(f"Upgrade {len(plan)} packages?", a.yes):
        die("cancelled, nothing was changed")
    names = {p.name for p, _ in old}
    reasons = {e["name"]: ("dependency" if e["name"] not in names else "keep") for e in plan}
    pkgfiles = [pkgmod.PackageFile(repomod.download(cfg, e)) for e in plan]
    # 'keep' = keep the reason recorded for the installed version
    reasons = {n: (db.get(n).info.get("reason", "explicit") if r == "keep" else r)
               for n, r in reasons.items()}
    tx.install(cfg, pkgfiles, reasons, assume_yes=True)


def cmd_check(cfg, a):
    """frost 0.2: look for updates without changing anything, for the update
    notifier. Writes a JSON status file anyone can read (default
    /var/lib/frost/updates.json)."""
    import json
    import time
    out = a.out or cfg.in_root(cfg.get("updates", "status"))
    status = {"checked": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "ok": True, "error": "",
              "updates": [], "restart": False, "download": 0}
    try:
        index = repomod.synced_index(cfg) if a.offline else repomod.sync(cfg)
        db = Database(cfg)
        old = repomod.outdated(index, db)
        plan = repomod.resolve(index, db, [p.name for p, _ in old]) if old else []
        restart = set(cfg.get("updates", "restart").split())
        for e in plan:
            inst = db.get(e["name"])
            tags = e.get("tags", "").split()
            if e["name"] in restart and "restart" not in tags:
                tags.append("restart")
            status["updates"].append({
                "name": e["name"], "old": inst.fullver if inst else "",
                "new": repomod.fullver(e), "description": e.get("description", ""),
                "notes": e.get("notes", ""), "tags": tags, "groups": e.get("groups", ""),
                # the download (a published index says it; else the installed size)
                "size": int(e.get("filesize") or e.get("size") or 0)})
            status["restart"] = status["restart"] or "restart" in tags
            status["download"] += status["updates"][-1]["size"]
    except FrostError as err:
        status["ok"], status["error"] = False, str(err)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out + ".part", "w") as f:
        json.dump(status, f, indent=1)
    os.chmod(out + ".part", 0o644)
    os.replace(out + ".part", out)
    if not status["ok"]:
        die(status["error"])
    n = len(status["updates"])
    ok(f"{n} update(s) available" if n else "everything is up to date")
    for u in status["updates"]:
        print(f"  {u['name']:28} {u['old'] or '(new)'} → {u['new']}"
              + (f"  [{' '.join(u['tags'])}]" if u["tags"] else ""))


def cmd_search(cfg, a):
    index = repomod.synced_index(cfg)
    db = Database(cfg)
    term = a.term.lower()
    for n, e in sorted(index.entries.items()):
        if term in n.lower() or term in e.get("description", "").lower():
            mark = " [installed]" if db.get(n) else ""
            print(f"{n} {repomod.fullver(e)}{mark}\n    {e.get('description', '')}")


def cmd_info(cfg, a):
    db = Database(cfg)
    for n in a.names:
        p = db.get(n)
        if p:
            info = p.info
        elif n.endswith(".frost") and os.path.isfile(n):
            info = pkgmod.PackageFile(n).info
        else:
            e = repomod.synced_index(cfg).get(n) if os.path.exists(
                os.path.join(cfg.db, "repo.index")) else None
            if not e:
                die(f"{n}: not installed and not in the package index")
            info = e
        for k in ("name", "version", "release", "description", "url", "license",
                  "groups", "depends", "makedepends", "backup", "reason", "builddate", "size"):
            v = info.get(k, "")
            if k == "size" and v:
                v = human_size(int(v))
            if v:
                print(f"{k:12} {v}")
        print()


def cmd_files(cfg, a):
    db = Database(cfg)
    p = db.get(a.name)
    files = p.files if p else (pkgmod.PackageFile(a.name).files
                               if os.path.isfile(a.name) else die(f"{a.name} is not installed"))
    for e in files:
        print(f"/{e.path}" + ("/" if e.type == "d" else f" -> {e.data}" if e.type == "l" else ""))


def cmd_owns(cfg, a):
    owners = Database(cfg).owners()
    rc = 0
    for f in a.paths:
        rel = os.path.normpath(os.path.abspath(f)).lstrip("/") if cfg.root == "/" else f.strip("/")
        o = owners.get(rel)
        if not o and cfg.root == "/":  # follow /bin → /usr/bin style links
            # (only the folders: a file that is itself a symlink is its own entry)
            a_ = os.path.abspath(f)
            real = os.path.join(os.path.realpath(os.path.dirname(a_)),
                                os.path.basename(a_)).lstrip("/")
            o, rel = owners.get(real), real
        if isinstance(o, set):
            print(f"/{rel} is a directory of: {' '.join(sorted(o))}")
        elif o:
            print(f"/{rel} belongs to {o}")
        else:
            print(f"/{rel} belongs to no package")
            rc = 1
    sys.exit(rc)


def cmd_list(cfg, a):
    for p in Database(cfg).all():
        if a.explicit and p.info.get("reason") != "explicit":
            continue
        print(f"{p.name} {p.fullver}")


def cmd_verify(cfg, a):
    dirs = a.unowned if a.unowned is not None else None
    if dirs == []:
        dirs = ["/usr"]
    n = tx.verify(cfg, a.names or None, unowned_dirs=dirs, quiet=a.quiet)
    if n:
        print(f"{n} problem(s) found")
        sys.exit(1)
    ok("everything checks out")


def cmd_repo(cfg, a):
    if a.action == "add":
        repomod.repo_add(cfg, a.files)
    elif a.action == "index":
        repomod.rebuild_index(cfg)


def cmd_key(cfg, a):
    key = cfg.get("keys", "signing")
    trusted = cfg.get("keys", "trusted")
    if a.action == "init":
        if os.path.exists(key):
            die(f"a signing key already exists at {key}")
        os.makedirs(os.path.dirname(key), exist_ok=True)
        old = os.umask(0o077)
        try:
            subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", key], check=True)
        finally:
            os.umask(old)
        ok(f"new signing key: {key}  (back this up!)")
        a.action = "export"
    if a.action == "export":
        os.makedirs(trusted, exist_ok=True)
        pub = os.path.join(trusted, f"{a.name or socket.gethostname()}.pub")
        subprocess.run(["openssl", "pkey", "-in", key, "-pubout", "-out", pub], check=True)
        os.chmod(pub, 0o644)
        ok(f"public key trusted: {pub}")


def cmd_rollback(cfg, a):
    if a.cleanup:
        snapmod.cleanup(cfg)
        return
    snapmod.rollback(cfg, a.n, a.yes)


def cmd_snapshots(cfg, a):
    snapmod.show(cfg)


# ---- Argument parsing -------------------------------------------------------
def parser():
    ap = argparse.ArgumentParser(prog="frost", description="ArcticOS package manager")
    ap.add_argument("--root", default="/", help="operate on another root directory")
    ap.add_argument("--conf", help="config file (default /etc/frost/frost.conf)")
    ap.add_argument("--version", action="version", version=f"frost {VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="command")

    def add(name, fn, help):
        p = sub.add_parser(name, help=help, description=help)
        p.set_defaults(fn=fn)
        return p

    p = add("build", cmd_build, "build packages from recipes")
    p.add_argument("recipes", nargs="+", help="recipe names or paths")
    p.add_argument("--check", action="store_true", help="run the test suite")
    p.add_argument("--no-sign", action="store_true", help="leave the package unsigned")
    p.add_argument("--add", action="store_true", help="add the result to the local repo")
    p.add_argument("--install", action="store_true", help="install the result")
    p.add_argument("--adopt", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--nodeps", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("-v", "--verbose", action="store_true", help="show the build output")

    p = add("install", cmd_install, "install packages (names, @groups or .frost files)")
    p.add_argument("targets", nargs="+")
    p.add_argument("-y", "--yes", action="store_true")
    p.add_argument("--asdeps", action="store_true", help="mark as installed for a dependency")
    p.add_argument("--nodeps", action="store_true", help="skip the dependency check")
    p.add_argument("--adopt", action="store_true",
                   help="take over existing unowned files (bootstrap only)")

    p = add("remove", cmd_remove, "remove packages")
    p.add_argument("names", nargs="+")
    p.add_argument("--cascade", action="store_true", help="also remove packages that need them")
    p.add_argument("-y", "--yes", action="store_true")

    p = add("autoremove", cmd_autoremove, "remove dependencies nothing needs any more")
    p.add_argument("-y", "--yes", action="store_true")
    add("sync", cmd_sync, "download the package index")
    p = add("update", cmd_update, "upgrade everything")
    p.add_argument("-y", "--yes", action="store_true")
    p = add("check", cmd_check, "look for updates without changing anything (for the update notifier)")
    p.add_argument("--offline", action="store_true", help="use the last downloaded index")
    p.add_argument("--out", help="where to write the status (default from frost.conf [updates])")
    p = add("search", cmd_search, "search package names and descriptions")
    p.add_argument("term")
    p = add("info", cmd_info, "show package details")
    p.add_argument("names", nargs="+")
    p = add("files", cmd_files, "list a package's files")
    p.add_argument("name")
    p = add("owns", cmd_owns, "which package a file belongs to")
    p.add_argument("paths", nargs="+")
    p = add("list", cmd_list, "list installed packages")
    p.add_argument("--explicit", action="store_true", help="only ones you asked for")
    p = add("verify", cmd_verify, "check installed files against their checksums")
    p.add_argument("names", nargs="*")
    p.add_argument("--unowned", nargs="*", metavar="DIR",
                   help="also list files no package owns (default dir: /usr)")
    p.add_argument("-q", "--quiet", action="store_true", help="only print problems")
    p = add("repo", cmd_repo, "manage the local repository")
    p.add_argument("action", choices=["add", "index"])
    p.add_argument("files", nargs="*")
    p = add("key", cmd_key, "manage signing keys")
    p.add_argument("action", choices=["init", "export"])
    p.add_argument("--name", help="name for the exported public key")
    p = add("rollback", cmd_rollback,
            "go back to a snapshot (default: to just before the last frost change)")
    p.add_argument("n", nargs="?", type=int, help="snapshot number (see 'frost snapshots')")
    p.add_argument("-y", "--yes", action="store_true")
    p.add_argument("--cleanup", action="store_true", help=argparse.SUPPRESS)
    add("snapshots", cmd_snapshots, "list the system snapshots")
    return ap


def main(argv=None):
    a = parser().parse_args(argv)
    cfg = Config(root=a.root, path=a.conf)
    try:
        a.fn(cfg, a)
    except FrostError as e:
        print(f"frost: error: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nfrost: interrupted", file=sys.stderr)
        sys.exit(130)
