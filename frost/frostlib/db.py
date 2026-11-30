"""The installed-package database: plain text under /var/lib/frost/db/<name>/.

  info           .FROSTINFO + 'reason = explicit|dependency' + install date
  files          the package's .FILES
  install        its .INSTALL script, if any (needed for pre_remove)
  files.pending  written before files are moved into place and removed after
                 the database is updated; if it's still there, that install
                 was interrupted.
"""
import os
import shutil

from .pkg import parse_files, format_files
from .util import atomic_write, read_kv, write_kv


class Installed:
    def __init__(self, db, name):
        self.db, self.name = db, name
        self.dir = os.path.join(db.dbdir, name)
        self._info = self._files = None

    @property
    def info(self):
        if self._info is None:
            with open(os.path.join(self.dir, "info")) as f:
                self._info = read_kv(f.read())
        return self._info

    @property
    def fullver(self):
        return f"{self.info['version']}-{self.info['release']}"

    @property
    def files(self):
        if self._files is None:
            p = os.path.join(self.dir, "files")
            with open(p) as f:
                self._files = parse_files(f.read())
        return self._files

    @property
    def depends(self):
        return self.info.get("depends", "").split()

    @property
    def install_script(self):
        p = os.path.join(self.dir, "install")
        return open(p).read() if os.path.exists(p) else ""


class Database:
    def __init__(self, cfg):
        self.cfg = cfg
        self.dbdir = os.path.join(cfg.db, "db")
        self._owners = None

    def names(self):
        if not os.path.isdir(self.dbdir):
            return []
        return sorted(n for n in os.listdir(self.dbdir)
                      if os.path.exists(os.path.join(self.dbdir, n, "info")))

    def get(self, name):
        return Installed(self, name) if name in self.names() else None

    def all(self):
        return [Installed(self, n) for n in self.names()]

    def owners(self):
        """path -> name of the package that owns it (directories can have many)."""
        if self._owners is None:
            own = {}
            for p in self.all():
                for e in p.files:
                    if e.type == "d":
                        own.setdefault(e.path, set()).add(p.name)
                    else:
                        own[e.path] = p.name
            self._owners = own
        return self._owners

    def pending(self):
        """{name: [Entry]} for installs that were interrupted."""
        out = {}
        if os.path.isdir(self.dbdir):
            for n in os.listdir(self.dbdir):
                p = os.path.join(self.dbdir, n, "files.pending")
                if os.path.exists(p):
                    with open(p) as f:
                        out[n] = parse_files(f.read())
        return out

    def provider(self, name):
        """Installed package satisfying 'name' (by name or 'provides')."""
        p = self.get(name)
        if p:
            return p
        for q in self.all():
            if name in q.info.get("provides", "").split():
                return q
        return None

    # ---- Writing -----------------------------------------------------------
    def mark_pending(self, name, entries):
        d = os.path.join(self.dbdir, name)
        os.makedirs(d, exist_ok=True)
        atomic_write(os.path.join(d, "files.pending"), format_files(entries))

    def record(self, name, info, entries, install_script, reason):
        d = os.path.join(self.dbdir, name)
        os.makedirs(d, exist_ok=True)
        atomic_write(os.path.join(d, "files"), format_files(entries))
        p = os.path.join(d, "install")
        if install_script:
            atomic_write(p, install_script)
        elif os.path.exists(p):
            os.unlink(p)
        atomic_write(os.path.join(d, "info"), write_kv(dict(info, reason=reason)))
        pend = os.path.join(d, "files.pending")
        if os.path.exists(pend):
            os.unlink(pend)
        self._owners = None

    def set_reason(self, name, reason):
        p = self.get(name)
        info = dict(p.info, reason=reason)
        atomic_write(os.path.join(p.dir, "info"), write_kv(info))

    def forget(self, name):
        d = os.path.join(self.dbdir, name)
        if os.path.isdir(d):
            shutil.rmtree(d)
        self._owners = None
