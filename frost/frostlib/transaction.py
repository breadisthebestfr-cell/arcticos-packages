"""Changing the system: install, remove, verify, hooks, snapshots.

Install order of events (docs/04-frost.md, "Transaction safety"):
  lock → signatures → dependency + file-conflict check (nothing touched yet)
  → snapper pre → per package: extract to staging, write files.pending,
  rename every file into place (atomic per file), update the db
  → hooks → snapper post.
"""
import errno
import fnmatch
import os
import shutil
import stat
import subprocess

from . import pkg as pkgmod
from . import snapshots as snapmod
from .db import Database
from .util import (FrostError, Lock, ask_yes_no, dep_satisfied, die, msg, ok,
                   parse_dep, sha256_file, warn)

# Directories frost never deletes, even when no package lists them any more.
def _protected(path):
    return path.count("/") < 2


# ---- Hooks ------------------------------------------------------------------
_HOOKS = [
    ("ldconfig", ["usr/lib/*.so*", "usr/lib32/*.so*", "etc/ld.so.conf*"],
     "ldconfig"),
    # packages declare their system users/groups in sysusers.d files
    ("system users", ["usr/lib/sysusers.d/*"], "systemd-sysusers"),
    # the trusted-certificate files programs read (/etc/ssl/certs, ca-bundle.crt)
    # are made from Mozilla's list on the system, by p11-kit's trust tool
    ("certificate stores", ["etc/ssl/certdata.txt", "etc/ssl/local/*", "usr/bin/trust"],
     "make-ca -r"),
    ("info dir", ["usr/share/info/*"],
     "cd /usr/share/info && rm -f dir && for f in *.info *.info.gz *.info.xz; do "
     "[ -e \"$f\" ] && install-info --dir-file=dir \"$f\" 2>/dev/null; done; true"),
    ("systemd units", ["usr/lib/systemd/*", "etc/systemd/*"],
     "[ -d /run/systemd/system ] && systemctl daemon-reload || true"),
    # a folder whose theme a package took away keeps only the cache this
    # hook made there: the cache goes, then the folder if it is empty (so the
    # theme really disappears from the lists; frost 0.1.8)
    ("icon cache", ["usr/share/icons/*"],
     "for d in /usr/share/icons/*/; do if [ -f \"$d/index.theme\" ]; then "
     "gtk-update-icon-cache -q -t -f \"$d\"; else rm -f \"$d/icon-theme.cache\"; "
     "rmdir \"$d\" 2>/dev/null; fi; done; true"),
    ("desktop database", ["usr/share/applications/*"],
     "update-desktop-database -q /usr/share/applications"),
    ("GSettings schemas", ["usr/share/glib-2.0/schemas/*"],
     "glib-compile-schemas /usr/share/glib-2.0/schemas"),
    ("font cache", ["usr/share/fonts/*"], "fc-cache -s"),
    ("MIME database", ["usr/share/mime/*"], "update-mime-database /usr/share/mime"),
    # gdk-pixbuf finds image loaders that come as modules (librsvg's SVG
    # loader, B11 part 3) through this list; its own PNG/JPEG are built in
    ("image loaders", ["usr/lib/gdk-pixbuf-2.0/*"],
     "command -v gdk-pixbuf-query-loaders >/dev/null 2>&1 || exit 0; "
     "gdk-pixbuf-query-loaders --update-cache"),
    ("kernel modules", ["usr/lib/modules/*"],
     "for d in /usr/lib/modules/*/; do v=$(basename \"$d\"); "
     "[ -e \"$d/modules.order\" ] && depmod \"$v\"; done; true"),
    # after depmod (hooks run in this order): one initramfs per installed kernel,
    # and none left behind for a removed kernel
    ("initramfs", ["usr/lib/modules/*", "usr/lib/dracut/*", "etc/dracut.conf*",
                   "usr/lib/firmware/*", "boot/vmlinuz-*", "usr/lib/systemd/systemd",
                   # dracut adds its btrfs module only when the btrfs tool exists
                   "usr/bin/btrfs",
                   # the boot animation lives in the initramfs too (Look track 2)
                   "usr/share/plymouth/*", "usr/lib/plymouth/*", "usr/libexec/plymouth/*",
                   "usr/bin/plymouth", "usr/bin/plymouthd", "usr/sbin/plymouthd", "etc/plymouth/*"],
     "command -v dracut >/dev/null 2>&1 || exit 0; "
     "for k in /boot/vmlinuz-*; do [ -e \"$k\" ] || continue; v=${k#/boot/vmlinuz-}; "
     "[ -d /usr/lib/modules/$v ] && dracut --force --quiet /boot/initramfs-$v.img $v; done; "
     "for i in /boot/initramfs-*.img; do [ -e \"$i\" ] || continue; v=${i#/boot/initramfs-}; "
     "v=${v%.img}; [ -e /boot/vmlinuz-$v ] || rm -f \"$i\"; done; true"),
    # after the initramfs: on an installed system (the installer made the boot
    # menu with grub-mkconfig) the menu is made again, so it lists the kernels
    # that are there now. The VM image's and the live ISO's menus are written
    # by build.sh, not by grub-mkconfig, and are left alone.
    ("boot menu", ["boot/vmlinuz-*", "boot/initramfs-*", "etc/default/grub", "etc/grub.d/*"],
     "[ -f /boot/grub/grub.cfg ] && grep -q '^### BEGIN /etc/grub.d/' /boot/grub/grub.cfg || exit 0; "
     "grub-mkconfig -o /boot/grub/grub.cfg"),
]


def run_hooks(cfg, touched):
    for title, patterns, script in _HOOKS:
        if not any(fnmatch.fnmatch(p, pat) for p in touched for pat in patterns):
            continue
        tool = script.split()[0]
        guard = "" if "/" in tool or tool in ("cd", "for", "[") else \
            f"command -v {tool} >/dev/null 2>&1 || exit 0; "
        _in_root(cfg, guard + script, f"hook: {title}")


def _in_root(cfg, script, what):
    if cfg.root == "/":
        cmd = ["bash", "-c", script]
    elif os.geteuid() == 0:
        cmd = ["chroot", cfg.root, "/bin/bash", "-c", script]
    else:
        warn(f"{what}: skipped (needs root to run inside {cfg.root})")
        return
    r = subprocess.run(cmd)
    if r.returncode == 0:
        ok(what)
    else:
        warn(f"{what}: failed (exit {r.returncode}); the install itself is complete")


def _install_script(cfg, script, func, *args):
    if not script or f"{func}()" not in script.replace(" ()", "()"):
        return
    body = f"{script}\n{func} {' '.join(args)}\n"
    _in_root(cfg, body, f"{func} script")


# ---- Snapshots (snapshots.py) ------------------------------------------------
def _snapper(cfg, kind, desc, pre=None):
    """A snapper pre/post snapshot around a change. Nothing happens unless /
    is btrfs with snapper set up (so never in a build chroot or --root)."""
    if not snapmod.available(cfg):
        return None
    try:
        n = snapmod.create(kind, desc, pre)
    except FrostError as e:
        if kind == "pre":
            die(f"{e} (nothing was changed)")
        warn(str(e))
        return None
    ok(f"snapshot {kind} #{n}")
    return n


# ---- Moving files -----------------------------------------------------------
def _place(src, dst):
    """Atomically put src at dst (same filesystem rename, or copy+rename)."""
    try:
        os.rename(src, dst)
    except OSError as e:
        if e.errno != errno.EXDEV:
            raise
        tmp = os.path.join(os.path.dirname(dst), f".{os.path.basename(dst)}.frost-tmp")
        if os.path.islink(src):
            os.symlink(os.readlink(src), tmp)
        else:
            shutil.copy2(src, tmp)
            st = os.lstat(src)
            os.chown(tmp, st.st_uid, st.st_gid)
            os.chmod(tmp, stat.S_IMODE(st.st_mode))
        os.rename(tmp, dst)


def _is_real_dir(path):
    return os.path.isdir(path) and not os.path.islink(path)


# ---- Install ----------------------------------------------------------------
def check_deps(db, pkgfiles):
    """Every dependency must be installed or be in this transaction."""
    incoming = {p.name: p for p in pkgfiles}
    provided = {}
    for p in pkgfiles:
        for prov in p.info.get("provides", "").split():
            provided[prov] = p
    missing = []
    for p in pkgfiles:
        for d in p.info.get("depends", "").split():
            name, op, want = parse_dep(d)
            have = incoming.get(name) or provided.get(name)
            ver = have.info["version"] if have else None
            if not have:
                inst = db.provider(name)
                ver = inst.info["version"] if inst else None
            if ver is None or not dep_satisfied(op, want, ver):
                missing.append(f"{p.name} needs {d}")
    return missing


def install(cfg, pkgfiles, reasons=None, adopt=False, assume_yes=False,
            check_signatures=True, nodeps=False):
    """Install/upgrade the given PackageFiles (already in dependency order)."""
    reasons = reasons or {}
    db = Database(cfg)
    with Lock(os.path.join(cfg.db, "lock")):
        pending = db.pending()
        for n in pending:
            warn(f"an earlier install of {n} was interrupted; it will be finished now"
                 if any(p.name == n for p in pkgfiles) else
                 f"an earlier install of {n} was interrupted: reinstall it to repair")
        if check_signatures:
            trusted = cfg.get("keys", "trusted")
            for p in pkgfiles:
                pkgmod.verify(p.path, trusted)
            ok(f"signatures OK ({len(pkgfiles)} package{'s' * (len(pkgfiles) != 1)})")
        if not nodeps:
            missing = check_deps(db, pkgfiles)
            if missing:
                die("missing dependencies:\n  " + "\n  ".join(missing))
        _check_conflicts(cfg, db, pkgfiles, pending, adopt)

        names = ", ".join(f"{p.name} {p.fullver}" for p in pkgfiles)
        pre = _snapper(cfg, "pre", f"frost install {names}"[:200])
        touched = set()
        for p in pkgfiles:
            touched |= _install_one(cfg, db, p, reasons.get(p.name, "explicit"))
        run_hooks(cfg, touched)
        if pre:
            _snapper(cfg, "post", "frost install", pre)


def _check_conflicts(cfg, db, pkgfiles, pending, adopt):
    owners = db.owners()
    upgrading = {p.name for p in pkgfiles}
    seen = {}
    problems, adopted = [], 0
    for p in pkgfiles:
        mine = {e.path for e in pending.get(p.name, [])}
        for e in p.files:
            target = cfg.in_root(e.path)
            if e.type == "d":
                if os.path.lexists(target) and not os.path.isdir(target):
                    problems.append(f"{e.path}: {p.name} needs a directory here, but it is a file")
                continue
            if e.path in seen and seen[e.path] != p.name:
                problems.append(f"{e.path}: in both {seen[e.path]} and {p.name}")
            seen[e.path] = p.name
            o = owners.get(e.path)
            if isinstance(o, set) or _is_real_dir(target):
                problems.append(f"{e.path}: {p.name} has a file here, but it is a directory")
            elif o and o != p.name and o not in upgrading:
                problems.append(f"{e.path}: already owned by {o}")
            elif o is None and os.path.lexists(target) and e.path not in mine:
                if adopt:
                    adopted += 1
                else:
                    problems.append(f"{e.path}: exists but no package owns it")
    if problems:
        shown = "\n  ".join(problems[:25])
        more = f"\n  … and {len(problems) - 25} more" if len(problems) > 25 else ""
        die(f"file conflicts, nothing was changed:\n  {shown}{more}")
    if adopted:
        ok(f"taking ownership of {adopted} existing unowned files (--adopt)")


def _install_one(cfg, db, p, reason):
    old = db.get(p.name)
    old_files = {e.path: e for e in old.files} if old else {}
    if old and reason == "dependency":
        reason = old.info.get("reason", "explicit")
    verb = "upgrading" if old and old.fullver != p.fullver else \
        "reinstalling" if old else "installing"
    msg(f"{verb} {p.name} {p.fullver}" + (f" (was {old.fullver})" if old and verb == "upgrading" else ""))

    staging = os.path.join(cfg.cache, "staging", p.name)
    if os.path.lexists(staging):
        shutil.rmtree(staging)
    p.extract(staging)
    db.mark_pending(p.name, p.files)

    backup = set(p.info.get("backup", "").split())
    touched = set()
    for e in p.files:  # directories first (the list is sorted, parents first)
        if e.type != "d":
            continue
        t = cfg.in_root(e.path)
        if not os.path.isdir(t):
            os.mkdir(t)
            uid, gid = map(int, e.owner.split(":"))
            try:
                os.chown(t, uid, gid)
            except PermissionError:
                pass
            os.chmod(t, e.mode)
    for e in p.files:
        if e.type == "d":
            continue
        src, dst = os.path.join(staging, e.path), cfg.in_root(e.path)
        touched.add(e.path)
        if e.path in backup and os.path.lexists(dst) and not os.path.islink(dst):
            current = sha256_file(dst)
            original = old_files[e.path].data if e.path in old_files else None
            if current != e.data and current != original:
                _place(src, dst + ".frostnew")
                warn(f"/{e.path} was changed by you; the new version is /{e.path}.frostnew")
                continue
        _place(src, dst)

    new_paths = {e.path for e in p.files}
    owners = db.owners()
    gone = [e for path, e in old_files.items() if path not in new_paths]
    _delete(cfg, p.name, gone, owners, backup=set())
    touched |= {e.path for e in gone}

    db.record(p.name, p.info, p.files, p.install_script, reason)
    shutil.rmtree(staging, ignore_errors=True)
    if verb == "upgrading":
        _install_script(cfg, p.install_script, "post_upgrade", p.fullver, old.fullver)
    elif verb == "installing":
        _install_script(cfg, p.install_script, "post_install", p.fullver)
    ok(f"{p.name} {p.fullver}: {len(p.files)} entries")
    return touched


def _delete(cfg, name, entries, owners, backup):
    """Remove a package's files (not ones another package owns now)."""
    dirs = []
    for e in entries:
        if e.type == "d":
            o = owners.get(e.path)
            if not (isinstance(o, set) and o - {name}):
                dirs.append(e.path)
            continue
        if owners.get(e.path, name) != name:
            continue
        t = cfg.in_root(e.path)
        if not os.path.lexists(t) or _is_real_dir(t):
            continue
        if e.path in backup and e.type == "f" and sha256_file(t) != e.data:
            os.replace(t, t + ".frostsave")
            warn(f"kept your changed /{e.path} as /{e.path}.frostsave")
            continue
        os.unlink(t)
    for d in sorted(dirs, key=lambda x: x.count("/"), reverse=True):
        if _protected(d):
            continue
        t = cfg.in_root(d)
        try:
            if _is_real_dir(t):
                os.rmdir(t)
        except OSError:
            pass  # not empty: something else still lives there


# ---- Remove -----------------------------------------------------------------
def reverse_deps(db, names):
    """Installed packages (outside `names`) that depend on any of `names`."""
    out = {}
    for q in db.all():
        if q.name in names:
            continue
        for d in q.depends:
            dn = parse_dep(d)[0]
            if dn in names or any(dn in (db.get(n).info.get("provides", "").split())
                                  for n in names if db.get(n)):
                out.setdefault(q.name, []).append(dn)
    return out


def remove(cfg, names, cascade=False, assume_yes=False):
    db = Database(cfg)
    with Lock(os.path.join(cfg.db, "lock")):
        for n in names:
            if not db.get(n):
                die(f"{n} is not installed")
        todo = set(names)
        while True:
            rd = reverse_deps(db, todo)
            if not rd:
                break
            if not cascade:
                lines = [f"{q} needs {', '.join(sorted(set(d)))}" for q, d in sorted(rd.items())]
                die("other packages depend on this:\n  " + "\n  ".join(lines) +
                    "\nremove those too with --cascade")
            todo |= set(rd)
        # dependents first, so nothing is left without what it needs
        order, left = [], set(todo)
        while left:
            free = sorted(n for n in left
                          if not any(n in [parse_dep(d)[0] for d in db.get(m).depends]
                                     for m in left - {n}))
            free = free or sorted(left)  # a cycle: any order will do
            order += free
            left -= set(free)
        msg("will remove: " + " ".join(order))
        if not ask_yes_no("Remove these packages?", assume_yes):
            die("cancelled, nothing was changed")
        pre = _snapper(cfg, "pre", "frost remove " + " ".join(order)[:200])
        touched = set()
        for n in order:
            p = db.get(n)
            _install_script(cfg, p.install_script, "pre_remove", p.fullver)
            backup = set(p.info.get("backup", "").split())
            _delete(cfg, n, p.files, db.owners(), backup)
            touched |= {e.path for e in p.files if e.type != "d"}
            db.forget(n)
            ok(f"removed {n} {p.fullver}")
        run_hooks(cfg, touched)
        if pre:
            _snapper(cfg, "post", "frost remove", pre)


# ---- Verify -----------------------------------------------------------------
def load_generated(cfg):
    p = cfg.in_root(cfg.get("system", "generated"))
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return [l.strip() for l in f if l.strip() and not l.startswith("#")]


def verify(cfg, names=None, unowned_dirs=None, quiet=False):
    """Returns the number of problems found (0 = all good)."""
    db = Database(cfg)
    pkgs = [db.get(n) or die(f"{n} is not installed") for n in names] if names else db.all()
    problems = 0
    for p in pkgs:
        backup = set(p.info.get("backup", "").split())
        bad = []
        for e in p.files:
            t = cfg.in_root(e.path)
            if not os.path.lexists(t):
                bad.append(f"missing   /{e.path}")
            elif e.type == "l":
                if not os.path.islink(t) or os.readlink(t) != e.data:
                    bad.append(f"changed   /{e.path} (link)")
            elif e.type == "d":
                if not os.path.isdir(t):
                    bad.append(f"changed   /{e.path} (not a directory)")
            elif os.path.islink(t) or not os.path.isfile(t):
                bad.append(f"changed   /{e.path} (not a file)")
            elif sha256_file(t) != e.data:
                if e.path not in backup:
                    bad.append(f"modified  /{e.path}")
            elif stat.S_IMODE(os.lstat(t).st_mode) != e.mode:
                bad.append(f"mode      /{e.path} ({stat.S_IMODE(os.lstat(t).st_mode):04o}, "
                           f"package has {e.mode:04o})")
        problems += len(bad)
        if bad:
            print(f"{p.name} {p.fullver}:")
            for b in bad:
                print(f"  {b}")
        elif not quiet:
            ok(f"{p.name} {p.fullver}")
    if not names:
        unmet = []
        for p in pkgs:
            for d in p.depends:
                n, op, want = parse_dep(d)
                have = db.provider(n)
                if not have or not dep_satisfied(op, want, have.info["version"]):
                    unmet.append(f"{p.name} needs {d}")
        problems += len(unmet)
        for u in unmet:
            print(f"  unmet dependency: {u}")
    if unowned_dirs:
        problems += report_unowned(cfg, db, unowned_dirs)
    return problems


def report_unowned(cfg, db, dirs):
    owners = db.owners()
    generated = load_generated(cfg)
    found = []
    for d in dirs:
        rel_top = d.strip("/")
        top = cfg.in_root(rel_top)
        for dirpath, dirnames, filenames in os.walk(top):
            rel_dir = os.path.relpath(dirpath, cfg.root)
            for n in sorted(filenames + [x for x in dirnames
                                         if os.path.islink(os.path.join(dirpath, x))]):
                rel = f"{rel_dir}/{n}"
                if rel in owners:
                    continue
                if any(fnmatch.fnmatch(rel, g) for g in generated):
                    continue
                found.append(rel)
    if found:
        print(f"unowned files ({len(found)}):")
        for f in found:
            print(f"  /{f}")
    else:
        ok(f"no unowned files in {', '.join(dirs)}")
    return len(found)
