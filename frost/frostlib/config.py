"""frost settings: /etc/frost/frost.conf (INI), overridable with $FROST_CONF.

Paths in [system] live inside the target root (--root); paths in [build],
[repo] and [keys] are paths on the machine frost runs on.
"""
import configparser
import os

DEFAULTS = {
    "system": {
        "db": "/var/lib/frost",
        "cache": "/var/cache/frost",
        "generated": "/etc/frost/generated.list",
    },
    "build": {
        "recipes": "/usr/src/arcticos/recipes",
        "builddir": "/var/tmp/frost",
        "sources": "/var/cache/frost/sources",
        "extra_sources": "",
        "pkgdest": "/var/cache/frost/pkgs",
        "logs": "/var/log/frost",
        "flags": "/etc/frost/build.conf",
        "libexec": "/usr/lib/frost/libexec",
        "builder": "ArcticOS",
    },
    "repo": {
        "local": "/srv/frost/repo",
        # the public ArcticOS package repository (frost 0.2)
        "url": "https://github.com/breadisthebestfr-cell/arcticos-packages/releases/download/repo",
    },
    "updates": {
        # what 'frost check' writes for the update notifier
        "status": "/var/lib/frost/updates.json",
        # packages that only take effect after a restart
        "restart": ("linux linux-firmware glibc systemd dbus mesa kwin plasma-workspace "
                    "qtbase qtdeclarative qtwayland sddm plymouth grub dracut"),
    },
    "keys": {
        "signing": "/etc/frost/keys/signing.key",
        "trusted": "/etc/frost/keys/trusted",
    },
}


class Config:
    def __init__(self, root="/", path=None):
        self.root = os.path.abspath(root)
        cp = configparser.ConfigParser(interpolation=None)
        cp.read_dict(DEFAULTS)
        path = path or os.environ.get("FROST_CONF") or "/etc/frost/frost.conf"
        if os.path.exists(path):
            cp.read(path)
        self.cp = cp
        # Running from a source checkout: find libexec next to frostlib.
        here = os.path.join(os.path.dirname(os.path.dirname(__file__)), "libexec")
        if not os.path.isdir(self.get("build", "libexec")) and os.path.isdir(here):
            cp.set("build", "libexec", here)

    def get(self, section, key):
        return self.cp.get(section, key)

    def in_root(self, path):
        """A [system] path, or any absolute path, placed inside --root."""
        return os.path.join(self.root, path.lstrip("/"))

    @property
    def db(self):
        return self.in_root(self.get("system", "db"))

    @property
    def cache(self):
        return self.in_root(self.get("system", "cache"))
