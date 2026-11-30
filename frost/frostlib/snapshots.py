"""Snapshots and rollback (docs/03-system-design.md, "Snapshots and rollback").

Layout (btrfs, top level = subvolid 5):
  @            mounted at /            <- the system; this is what rollback replaces
  @snapshots   mounted at /.snapshots  <- snapper's snapshots: N/snapshot (read-only)
  @home, @var_log, @var_cache          <- kept as they are by a rollback

Snapper makes the snapshots (frost calls it with --no-dbus, so no daemon is
needed). A rollback to snapshot N:
  1. snapper takes a snapshot of the current system first (so it can be undone)
  2. on the top level: rename @ to @old-<time>, then snapshot N/snapshot -> new @
  3. the user restarts; the old system (@old-*) is deleted at the next boot by
     frost-rollback-cleanup.service ('frost rollback --cleanup').
The kernel and /boot live inside @, so they roll back together with it.
"""
import csv
import io
import os
import shutil
import subprocess
import time

from .util import FrostError, ask_yes_no, die, msg, ok, warn

TOP = "/run/frost/btrfs-top"
SNAPPER = ["snapper", "--no-dbus", "-c", "root"]


def _unescape(s):
    # mountinfo escapes spaces etc. as \040
    return s.encode().decode("unicode_escape") if "\\" in s else s


def mount_of(path):
    """(subvolume root, fstype, source device) of the mount at path, or None."""
    found = None
    with open("/proc/self/mountinfo") as f:
        for line in f:
            left, _, right = line.partition(" - ")
            a, b = left.split(), right.split()
            if _unescape(a[4]) == path:
                found = (_unescape(a[3]), b[0], b[1])  # the last one wins (mounted on top)
    return found


def available(cfg):
    """True when / is btrfs with snapper set up for it (not in a build chroot)."""
    if cfg.root != "/" or not shutil.which("snapper"):
        return False
    if not os.path.exists("/etc/snapper/configs/root"):
        return False
    root = mount_of("/")
    return bool(root and root[1] == "btrfs" and os.path.ismount("/.snapshots"))


def create(kind, desc, pre=None, important=False):
    cmd = SNAPPER + ["create", "-t", kind, "-c", "number", "-d", desc[:200], "-p"]
    if pre:
        cmd += ["--pre-number", pre]
    if important:
        cmd += ["--userdata", "important=yes"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise FrostError(f"snapper {kind} snapshot failed: {r.stderr.strip()}")
    return r.stdout.strip()


def listing():
    r = subprocess.run(SNAPPER + ["--csvout", "list", "--type", "all", "--columns",
                                  "number,type,pre-number,date,description"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise FrostError(f"snapper list failed: {r.stderr.strip()}")
    rows = list(csv.DictReader(io.StringIO(r.stdout)))
    return [row for row in rows if row["number"] != "0"]   # 0 = "current"


def _need(cfg):
    if os.geteuid() != 0:
        die("this needs root")
    if not available(cfg):
        die("snapshots aren't set up here (/ must be btrfs with /.snapshots and snapper)")


def show(cfg):
    if not available(cfg):
        die("snapshots aren't set up here (/ must be btrfs with /.snapshots and snapper)")
    rows = listing()
    if not rows:
        msg("no snapshots yet")
        return
    print(f"{'#':>4}  {'kind':<6} {'date':<20} description")
    for row in rows:
        kind = row["type"]
        desc = row["description"] or ""
        if kind == "post" and row["pre-number"]:
            desc = f"{desc} (after #{row['pre-number']})".strip()
        print(f"{row['number']:>4}  {kind:<6} {row['date'][:19]:<20} {desc}")


def _layout():
    root = mount_of("/")
    snaps = mount_of("/.snapshots")
    if not root or root[0] != "/@" or not snaps or snaps[1] != "btrfs":
        die("rollback needs the ArcticOS layout: / on subvolume @ and /.snapshots on @snapshots"
            + (f" (/ is on {root[0]})" if root else ""))
    return root[2], snaps[0].lstrip("/")


class _Top:
    """The btrfs top level (subvolid=5), mounted for a moment under /run."""
    def __init__(self, device):
        self.device = device

    def __enter__(self):
        os.makedirs(TOP, exist_ok=True)
        subprocess.run(["mount", "-t", "btrfs", "-o", "subvolid=5", self.device, TOP], check=True)
        return TOP

    def __exit__(self, *exc):
        subprocess.run(["umount", TOP], check=False)
        try:
            os.rmdir(TOP)
        except OSError:
            pass


def rollback(cfg, number=None, assume_yes=False):
    _need(cfg)
    device, snapdir = _layout()
    rows = listing()
    if number is None:
        pres = [r for r in rows if r["type"] == "pre"]
        if not pres:
            die("there's no frost snapshot to go back to yet")
        target = pres[-1]
    else:
        target = next((r for r in rows if r["number"] == str(number)), None)
        if not target:
            die(f"there's no snapshot #{number} (see 'frost snapshots')")
    n = target["number"]
    if not os.path.isdir(f"/.snapshots/{n}/snapshot"):
        die(f"snapshot #{n} has no files at /.snapshots/{n}/snapshot")
    msg(f"Go back to snapshot #{n} ({target['date'][:19]}, {target['description'] or 'no description'}).")
    msg("Programs and settings return to that moment. /home, /var/log and /var/cache stay as they are.")
    msg("The current system is saved as a snapshot first, so this can be undone.")
    if not ask_yes_no("Roll back?", assume_yes):
        die("nothing changed")
    before = create("single", f"before rollback to #{n}", important=True)
    ok(f"current system saved as snapshot #{before}")
    old = "@old-" + time.strftime("%Y%m%d-%H%M%S")
    with _Top(device) as top:
        src = os.path.join(top, snapdir, n, "snapshot")
        os.rename(os.path.join(top, "@"), os.path.join(top, old))
        r = subprocess.run(["btrfs", "-q", "subvolume", "snapshot", src, os.path.join(top, "@")],
                           capture_output=True, text=True)
        if r.returncode != 0:
            os.rename(os.path.join(top, old), os.path.join(top, "@"))
            raise FrostError(f"couldn't restore snapshot #{n}: {r.stderr.strip()} (nothing changed)")
    ok(f"snapshot #{n} restored")
    msg(f"Restart to finish. To undo after the restart: frost rollback {before}")


def cleanup(cfg):
    """At boot: delete the old systems (@old-*) earlier rollbacks left behind."""
    if os.geteuid() != 0 or not available(cfg):
        return
    root = mount_of("/")
    if root[0] != "/@":
        return   # booted from something else (e.g. a snapshot): leave everything alone
    with _Top(root[2]) as top:
        for name in sorted(os.listdir(top)):
            if name.startswith("@old-"):
                r = subprocess.run(["btrfs", "-q", "subvolume", "delete", "-R", os.path.join(top, name)],
                                   capture_output=True, text=True)
                if r.returncode == 0:
                    ok(f"deleted the old system {name}")
                else:
                    warn(f"couldn't delete {name}: {r.stderr.strip()}")
