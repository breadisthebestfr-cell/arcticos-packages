"""Small helpers shared by all of frost: messages, hashing, versions, files."""
import fcntl
import hashlib
import os
import re
import subprocess
import sys

USE_COLOR = sys.stdout.isatty()


def _c(code, text):
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def msg(text):
    print(_c("1;36", "==> ") + text, flush=True)


def ok(text):
    print(_c("32", "  ✓ ") + text, flush=True)


def warn(text):
    print(_c("33", "  ! ") + text, file=sys.stderr, flush=True)


class FrostError(Exception):
    """An error frost explains to the user and then stops."""


def die(text):
    raise FrostError(text)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ---- Versions --------------------------------------------------------------
# Compares like pacman/rpm: "1.10" > "1.9", "2.0" > "2.0rc1" is NOT assumed;
# digits beat letters, and a longer version beats its prefix.
_SEG = re.compile(r"\d+|[A-Za-z]+")


def vercmp(a, b):
    if a == b:
        return 0
    sa, sb = _SEG.findall(a), _SEG.findall(b)
    for x, y in zip(sa, sb):
        if x.isdigit() and y.isdigit():
            x, y = int(x), int(y)
        elif x.isdigit():
            return 1
        elif y.isdigit():
            return -1
        if x != y:
            return 1 if x > y else -1
    return (len(sa) > len(sb)) - (len(sa) < len(sb))


def fullver_cmp(a, b):
    """Compare 'version-release' strings."""
    va, _, ra = a.rpartition("-")
    vb, _, rb = b.rpartition("-")
    return vercmp(va, vb) or vercmp(ra, rb)


_DEP = re.compile(r"^([A-Za-z0-9@._+-]+?)(?:(>=|<=|=|<|>)([^<>=\s]+))?$")


def parse_dep(text):
    """'zlib>=1.3' -> ('zlib', '>=', '1.3'); 'zlib' -> ('zlib', None, None)."""
    m = _DEP.match(text.strip())
    if not m or (m.group(2) and not m.group(3)):
        die(f"bad dependency: {text!r}")
    return m.group(1), m.group(2), m.group(3)


def dep_satisfied(op, want, have_version):
    if not op:
        return True
    c = vercmp(have_version, want)
    return {">=": c >= 0, "<=": c <= 0, "=": c == 0, "<": c < 0, ">": c > 0}[op]


# ---- Files -----------------------------------------------------------------
def atomic_write(path, text, mode=0o644):
    tmp = f"{path}.frost-tmp"
    with open(tmp, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def read_kv(text):
    """'key = value' lines -> dict (later keys win; '#' starts a comment)."""
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        out[k.strip()] = v.strip()
    return out


def write_kv(d):
    return "".join(f"{k} = {v}\n" for k, v in d.items())


class Lock:
    """Exclusive lock so two frost processes never change the system at once."""

    def __init__(self, path):
        self.path = path
        self.fd = None

    def __enter__(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(self.fd)
            die(f"another frost is running (lock: {self.path})")
        return self

    def __exit__(self, *exc):
        fcntl.flock(self.fd, fcntl.LOCK_UN)
        os.close(self.fd)


def run(cmd, **kw):
    """Run a command; raise a FrostError (with the command) if it fails."""
    r = subprocess.run(cmd, **kw)
    if r.returncode != 0:
        die(f"command failed ({r.returncode}): {' '.join(map(str, cmd))}")
    return r


def ask_yes_no(question, assume_yes=False):
    if assume_yes:
        return True
    try:
        return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def human_size(n):
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
