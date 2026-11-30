"""frost build: recipe → signed .frost package.

v0.1 builds on the running system (inside the ArcticOS chroot during the
bootstrap). Clean per-build chroots with only the declared dependencies come
once the base system is itself made of frost packages (planned for v0.2).
"""
import datetime
import os
import shutil
import subprocess
import time
import urllib.request

from . import pkg as pkgmod
from .util import die, msg, ok, sha256_file, warn

ARCHIVES = (".tar", ".tar.gz", ".tgz", ".tar.xz", ".txz", ".tar.bz2", ".tbz2",
            ".tar.zst", ".tar.lz", ".zip")
# usrmerge: installs into /bin, /sbin, /lib, /lib32 land in /usr (as on the
# real system, where those are symlinks).
SKELETON = {"bin": "usr/bin", "sbin": "usr/sbin", "lib": "usr/lib", "lib32": "usr/lib32"}
ALLOWED_TOP = {"usr", "etc", "var", "opt", "srv", "boot", "lib64"}
NEVER_PACKAGE = {"run", "tmp", "dev", "proc", "sys"}
# Standard directories that exist on every system, made in $PKG before package()
# so book commands like 'cp -R doc -T $PKG/usr/share/doc/foo' work as they did
# in B3. Any that stay empty are removed again before packaging.
STANDARD_DIRS = ["usr/include", "usr/share/doc", "usr/share/info", "usr/share/locale",
                 "usr/share/misc", "usr/share/pkgconfig", "usr/lib/pkgconfig",
                 "usr/lib32/pkgconfig", "usr/libexec", "etc"] + \
                [f"usr/share/man/man{i}" for i in range(1, 9)]


def _is_archive(name):
    return name.endswith(ARCHIVES)


def _split_source(src):
    """'name::url' → (name, url); 'url' → (basename, url)."""
    if "::" in src:
        name, url = src.split("::", 1)
        return name, url
    return os.path.basename(src.rstrip("/")), src


def fetch_sources(cfg, recipe, srcdir):
    cache = cfg.get("build", "sources")
    look = [d for d in cfg.get("build", "extra_sources").split() if d] + [cache]
    for src, want in zip(recipe.source, recipe.sha256):
        name, url = _split_source(src)
        if "://" in url:
            path = next((os.path.join(d, name) for d in look
                         if os.path.isfile(os.path.join(d, name))), None)
            if not path:
                os.makedirs(cache, exist_ok=True)
                path = os.path.join(cache, name)
                msg(f"downloading {url}")
                tmp = path + ".part"
                try:
                    with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as f:
                        shutil.copyfileobj(r, f)
                except OSError as e:
                    die(f"download failed: {url}: {e}")
                os.replace(tmp, path)
        else:
            path = os.path.join(recipe.dir, url)
            if not os.path.exists(path):
                die(f"recipe file missing: {path}")
        if want == "SKIP":
            if "://" in url:
                die(f"{name}: downloads must have a real sha256, not SKIP")
        else:
            have = sha256_file(path)
            if have != want:
                die(f"checksum mismatch for {name}:\n  expected {want}\n  got      {have}")
        dst = os.path.join(srcdir, name)
        if os.path.isdir(path):
            shutil.copytree(path, dst, symlinks=True)
        else:
            shutil.copy2(path, dst)
    ok(f"{len(recipe.source)} source file(s) verified")


def _unpack(archive, dest):
    os.makedirs(dest, exist_ok=True)
    if archive.endswith(".zip"):
        tmp = dest + ".zip-tmp"
        subprocess.run(["python3", "-m", "zipfile", "-e", archive, tmp], check=True)
        inner = os.listdir(tmp)
        top = os.path.join(tmp, inner[0]) if len(inner) == 1 else tmp
        for n in os.listdir(top):
            shutil.move(os.path.join(top, n), dest)
        shutil.rmtree(tmp)
    else:
        # Some tarballs (AppStream) store their paths as ./name-1.0/...: then
        # the top folder is the second part of the path, not the first
        # (a flat ./configure-style tarball keeps the normal 1)
        first = _first_member(archive)
        strip = 2 if first.startswith("./") and "/" in first[2:] else 1
        subprocess.run(["tar", "-xf", archive, "-C", dest, f"--strip-components={strip}",
                        "--no-same-owner"], check=True)


def _first_member(archive):
    """The first path in a tarball other than "./" (tar is stopped as soon
    as it's read)."""
    p = subprocess.Popen(["tar", "-tf", archive], stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True)
    first = ""
    for line in p.stdout:
        first = line.rstrip("\n")
        if first != "./":
            break
    p.kill()
    p.wait()
    return first


def _make_skeleton(pkgroot):
    for link, target in SKELETON.items():
        os.makedirs(os.path.join(pkgroot, target), exist_ok=True)
        os.symlink(target, os.path.join(pkgroot, link))
    for d in STANDARD_DIRS:
        os.makedirs(os.path.join(pkgroot, d), exist_ok=True)


def _clean_package(recipe, pkgroot):
    for link in SKELETON:
        p = os.path.join(pkgroot, link)
        if os.path.islink(p):
            os.unlink(p)
        elif os.path.exists(p):
            die(f"package() replaced the /{link} symlink with a real directory")
    for target in sorted(set(STANDARD_DIRS) | {"usr/share/man", "usr/share"} | set(SKELETON.values()),
                         reverse=True) + ["usr"]:
        p = os.path.join(pkgroot, target)
        if os.path.isdir(p) and not os.listdir(p):
            os.rmdir(p)
    for top in sorted(os.listdir(pkgroot)):
        if top in NEVER_PACKAGE:
            warn(f"dropping /{top} from the package (it is created at runtime)")
            shutil.rmtree(os.path.join(pkgroot, top))
        elif top not in ALLOWED_TOP:
            die(f"package() installed into /{top}, which packages may not use "
                f"(allowed: {', '.join(sorted(ALLOWED_TOP))})")
    info_dir = os.path.join(pkgroot, "usr/share/info/dir")
    if os.path.exists(info_dir):
        os.unlink(info_dir)  # regenerated by the 'info dir' hook
    if "keepla" not in recipe.options:  # libtool archives (as the book's 8.84)
        for libdir in ("usr/lib", "usr/lib32", "usr/libexec"):
            for dirpath, _, filenames in os.walk(os.path.join(pkgroot, libdir)):
                for n in filenames:
                    if n.endswith(".la"):
                        os.unlink(os.path.join(dirpath, n))


def build(cfg, recipe, check=False, sign=True, verbose=False, logdir=None):
    """Build `recipe`; returns the path of the signed package."""
    name = recipe.name
    top = os.path.join(cfg.get("build", "builddir"), name)
    if os.path.lexists(top):
        shutil.rmtree(top)
    srcdir, work, pkgroot = (os.path.join(top, d) for d in ("sources", "src", "pkg"))
    for d in (srcdir, work, pkgroot):
        os.makedirs(d)
    if os.geteuid() != 0:
        warn("building as a normal user: files in the package will belong to you")

    msg(f"building {name} {recipe.fullver}")
    fetch_sources(cfg, recipe, srcdir)
    first = _split_source(recipe.source[0])[0] if recipe.source else None
    if first and _is_archive(first):
        _unpack(os.path.join(srcdir, first), work)
    _make_skeleton(pkgroot)

    logdir = logdir or cfg.get("build", "logs")
    os.makedirs(logdir, exist_ok=True)
    log = os.path.join(logdir, f"{name}.log")
    env = {
        "PATH": "/usr/bin:/usr/sbin", "HOME": "/root", "TERM": os.environ.get("TERM", "linux"),
        "RECIPE": recipe.path, "S": work, "SRCDIR": srcdir, "PKG": pkgroot,
        "FROST_FLAGS": cfg.get("build", "flags"), "FROST_CHECK": "1" if check else "0",
        # extra archives unpacked by recipes (docs, tzdata, …) must not carry the
        # upstream author's uid/gid into packages (tar keeps them when run as root)
        "TAR_OPTIONS": "--no-same-owner",
    }
    for k in ("MAKEFLAGS", "NINJAJOBS", "TESTSUITEFLAGS"):
        if k in os.environ:
            env[k] = os.environ[k]
    driver = os.path.join(cfg.get("build", "libexec"), "build-driver.sh")
    t0 = time.time()
    with open(log, "w") as f:
        if verbose:
            p = subprocess.Popen(["bash", driver], env=env, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, cwd=work)
            for line in p.stdout:
                f.buffer.write(line)
                print(line.decode(errors="replace"), end="")
            rc = p.wait()
        else:
            rc = subprocess.run(["bash", driver], env=env, stdout=f,
                                stderr=subprocess.STDOUT, cwd=work).returncode
    dt = int(time.time() - t0)
    if rc != 0:
        with open(log, errors="replace") as f:
            tail = f.readlines()[-40:]
        print(f"----- last 40 lines of {log} -----\n" + "".join(tail), end="")
        die(f"{name} failed to build (build folder kept: {top})")
    with open(log, errors="replace") as f:
        for line in f:
            if line.startswith("FROST_CHECK_RC="):
                rc_t = line.strip().split("=")[1]
                (ok if rc_t == "0" else warn)(f"test suite exit code {rc_t} (log: {log})")

    _clean_package(recipe, pkgroot)
    # Every regular file under /etc is a config file the user may edit, so it
    # is always treated as 'backup' (plus anything the recipe lists).
    backup = list(recipe.backup)
    for dirpath, _, filenames in os.walk(os.path.join(pkgroot, "etc")):
        for n in filenames:
            full = os.path.join(dirpath, n)
            rel = os.path.relpath(full, pkgroot)
            if not os.path.islink(full) and rel not in backup:
                backup.append(rel)
    info = {
        "name": name, "version": recipe.version, "release": recipe.release,
        "description": recipe.description, "url": recipe.vars.get("url", ""),
        "license": recipe.vars.get("license", ""),
        "groups": " ".join(recipe.groups), "depends": " ".join(recipe.depends),
        "makedepends": " ".join(recipe.makedepends), "backup": " ".join(sorted(backup)),
        "arch": "x86_64", "origin": "recipe",
        "builddate": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        # (frost 0.2: a name from the settings, not the computer's name: the
        # packages are published)
        "builder": cfg.get("build", "builder"),
    }
    # frost 0.2: what the update notifier says about this version, in plain
    # words (one line), and its tags (security, gaming, restart)
    notes = " ".join(str(recipe.vars.get("notes", "")).split())
    if notes:
        info["notes"] = notes
    if recipe.tags:
        info["tags"] = " ".join(recipe.tags)
    dest = cfg.get("build", "pkgdest")
    os.makedirs(dest, exist_ok=True)
    out = os.path.join(dest, recipe.pkgfile)
    script = os.path.join(recipe.dir, "install")
    entries = pkgmod.create(pkgroot, info, out, script if os.path.isfile(script) else None)
    if sign:
        pkgmod.sign(out, cfg.get("keys", "signing"))
    nfiles = sum(e.type != "d" for e in entries)
    ok(f"{recipe.pkgfile}: {nfiles} files, built in {dt // 60}m{dt % 60:02d}s"
       + (", signed" if sign else ""))
    shutil.rmtree(top)
    return out
