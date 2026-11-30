"""The .frost package file: a tar.zst with .FROSTINFO and .FILES first.

  .FROSTINFO   key = value lines (name, version, depends, …)
  .FILES       one entry per line, tab-separated:
               type  mode  uid:gid  data  path
               type f (data = sha256), l (data = link target), d (data = -)
  .INSTALL     optional shell hooks (post_install / post_upgrade / pre_remove)
  usr/…        the files

Signature: name.frost.sig is an ed25519 signature (openssl) over the line
  "frost-sig-v1 <basename> <sha256 of the .frost file>\n"
so the signer never has to load a huge package into memory.
"""
import os
import stat
import subprocess
import tempfile

from .util import die, read_kv, sha256_file, write_kv, run

META = (".FROSTINFO", ".FILES", ".INSTALL")
TAR = ["tar", "--zstd"]


# ---- File lists -------------------------------------------------------------
class Entry:
    __slots__ = ("type", "mode", "owner", "data", "path")

    def __init__(self, type, mode, owner, data, path):
        self.type, self.mode, self.owner, self.data, self.path = type, mode, owner, data, path

    def line(self):
        return f"{self.type}\t{self.mode:04o}\t{self.owner}\t{self.data}\t{self.path}\n"


def parse_files(text):
    out = []
    for line in text.splitlines():
        if not line:
            continue
        t, mode, owner, data, path = line.split("\t", 4)
        out.append(Entry(t, int(mode, 8), owner, data, path))
    return out


def format_files(entries):
    return "".join(e.line() for e in entries)


def scan_tree(top):
    """Every entry below `top`, as Entries with paths relative to it."""
    out = []
    for dirpath, dirnames, filenames in os.walk(top):
        dirnames.sort()
        rel_dir = os.path.relpath(dirpath, top)
        names = sorted(dirnames + filenames)
        for n in names:
            full = os.path.join(dirpath, n)
            rel = n if rel_dir == "." else f"{rel_dir}/{n}"
            if rel in META:
                continue
            if "\n" in rel or "\t" in rel:
                die(f"file name with a tab or newline: {rel!r}")
            st = os.lstat(full)
            owner = f"{st.st_uid}:{st.st_gid}"
            mode = stat.S_IMODE(st.st_mode)
            if stat.S_ISLNK(st.st_mode):
                out.append(Entry("l", 0o777, owner, os.readlink(full), rel))
            elif stat.S_ISDIR(st.st_mode):
                out.append(Entry("d", mode, owner, "-", rel))
            elif stat.S_ISREG(st.st_mode):
                out.append(Entry("f", mode, owner, sha256_file(full), rel))
            else:
                die(f"unsupported file type in package (device/fifo/socket): {rel}")
    return out


# ---- Creating ---------------------------------------------------------------
def create(pkgroot, info, outfile, install_script=None):
    """Write the package; returns the Entries it contains."""
    entries = scan_tree(pkgroot)
    size = sum(os.lstat(os.path.join(pkgroot, e.path)).st_size
               for e in entries if e.type == "f")
    info = dict(info, size=str(size))
    with open(os.path.join(pkgroot, ".FROSTINFO"), "w") as f:
        f.write(write_kv(info))
    with open(os.path.join(pkgroot, ".FILES"), "w") as f:
        f.write(format_files(entries))
    meta = [".FROSTINFO", ".FILES"]
    if install_script:
        with open(install_script) as src, open(os.path.join(pkgroot, ".INSTALL"), "w") as f:
            f.write(src.read())
        meta.append(".INSTALL")
    tops = sorted(n for n in os.listdir(pkgroot) if n not in META)
    tmp = outfile + ".part"
    run(["tar", "--use-compress-program=zstd -T0 -9", "--numeric-owner",
         "--xattrs", "--no-recursion", "-cf", tmp, "-C", pkgroot] + meta +
        ["--recursion", "--sort=name"] + tops)
    os.replace(tmp, outfile)
    for m in meta:
        os.unlink(os.path.join(pkgroot, m))
    return entries


# ---- Reading ----------------------------------------------------------------
def read_member(pkgfile, member):
    """One metadata file from the package ('' if it isn't there)."""
    r = subprocess.run(TAR + ["-xOf", pkgfile, "--occurrence=1", member],
                       capture_output=True)
    if r.returncode != 0:
        if b"Not found in archive" in r.stderr:
            return ""
        die(f"cannot read {member} from {pkgfile}: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout.decode()


class PackageFile:
    def __init__(self, path):
        self.path = os.path.abspath(path)
        if not os.path.isfile(self.path):
            die(f"no such package file: {path}")
        self.info = read_kv(read_member(self.path, ".FROSTINFO"))
        if not self.info.get("name"):
            die(f"{path} is not a frost package (no .FROSTINFO)")
        self._files = None
        self._install = None

    @property
    def name(self):
        return self.info["name"]

    @property
    def fullver(self):
        return f"{self.info['version']}-{self.info['release']}"

    @property
    def files(self):
        if self._files is None:
            self._files = parse_files(read_member(self.path, ".FILES"))
        return self._files

    @property
    def install_script(self):
        if self._install is None:
            self._install = read_member(self.path, ".INSTALL")
        return self._install

    def extract(self, dest):
        os.makedirs(dest, exist_ok=True)
        run(TAR + ["-xpf", self.path, "--numeric-owner", "--xattrs",
                   "-C", dest] + [f"--exclude={m}" for m in META] +
            ["--no-overwrite-dir"])


# ---- Signatures -------------------------------------------------------------
def _sig_text(path):
    return f"frost-sig-v1 {os.path.basename(path)} {sha256_file(path)}\n".encode()


def sign(path, keyfile):
    if not os.path.isfile(keyfile):
        die(f"no signing key at {keyfile} (create one with: frost key init)")
    with tempfile.NamedTemporaryFile() as t:
        t.write(_sig_text(path))
        t.flush()
        run(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", keyfile,
             "-in", t.name, "-out", path + ".sig"])


def verify(path, trusted_dir):
    """Raise unless path.sig is a valid signature by one of the trusted keys."""
    sig = path + ".sig"
    if not os.path.isfile(sig):
        die(f"{os.path.basename(path)} is not signed (no .sig file); frost refuses unsigned packages")
    keys = sorted(os.path.join(trusted_dir, k) for k in os.listdir(trusted_dir)
                  if k.endswith(".pub")) if os.path.isdir(trusted_dir) else []
    if not keys:
        die(f"no trusted keys in {trusted_dir}")
    with tempfile.NamedTemporaryFile() as t:
        t.write(_sig_text(path))
        t.flush()
        for k in keys:
            r = subprocess.run(["openssl", "pkeyutl", "-verify", "-rawin", "-pubin",
                                "-inkey", k, "-in", t.name, "-sigfile", sig],
                               capture_output=True)
            if r.returncode == 0:
                return os.path.basename(k)
    die(f"BAD SIGNATURE on {os.path.basename(path)}: not signed by any trusted key")
