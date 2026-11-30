"""Reading recipes (recipes/<category>/<name>/recipe, shell syntax)."""
import os
import subprocess

from .util import die, parse_dep

ARRAYS = ("groups", "source", "sha256", "depends", "makedepends", "backup", "options", "tags")
REQUIRED = ("name", "version", "release", "description")


class Recipe:
    def __init__(self, path):
        if os.path.isdir(path):
            path = os.path.join(path, "recipe")
        if not os.path.isfile(path):
            die(f"no recipe at {path}")
        self.path = os.path.abspath(path)
        self.dir = os.path.dirname(self.path)
        self.functions = set()
        self.vars = {k: [] for k in ARRAYS}
        self._load()

    def _load(self):
        from .config import Config  # only for libexec lookup
        dump = os.path.join(Config().get("build", "libexec"), "recipe-dump.sh")
        r = subprocess.run(["bash", dump, self.path], capture_output=True)
        if r.returncode != 0:
            die(f"recipe {self.path} has an error:\n{r.stderr.decode(errors='replace')}")
        items = r.stdout.decode().split("\0")
        i = 0
        while i < len(items) and items[i]:
            kind = items[i]
            if kind == "S":
                self.vars[items[i + 1]] = items[i + 2]
                i += 3
            elif kind == "A":
                n = int(items[i + 2])
                self.vars[items[i + 1]] = items[i + 3:i + 3 + n]
                i += 3 + n
            elif kind == "F":
                self.functions.add(items[i + 1])
                i += 2
            else:
                die(f"internal: bad recipe dump at {kind!r}")
        for k in REQUIRED:
            if not self.vars.get(k):
                die(f"recipe {self.path}: '{k}' is not set")
        if isinstance(self.vars.get("source"), str) or isinstance(self.vars.get("sha256"), str):
            die(f"recipe {self.path}: source and sha256 must be arrays: source=(…)")
        if len(self.vars["source"]) != len(self.vars["sha256"]):
            die(f"recipe {self.path}: {len(self.vars['source'])} sources but "
                f"{len(self.vars['sha256'])} sha256 sums")
        for d in self.depends + self.makedepends:
            parse_dep(d)
        if "package" not in self.functions:
            die(f"recipe {self.path}: needs a package() function")

    def __getattr__(self, key):
        v = self.__dict__.get("vars", {})
        if key in v:
            return v[key]
        raise AttributeError(key)

    @property
    def fullver(self):
        return f"{self.version}-{self.release}"

    @property
    def pkgfile(self):
        return f"{self.name}-{self.fullver}.frost"


def find_recipe(name_or_path, recipes_dir):
    """A path to a recipe (dir or file), or a package name under recipes_dir."""
    if os.path.exists(name_or_path):
        return Recipe(name_or_path)
    for cat in sorted(os.listdir(recipes_dir)) if os.path.isdir(recipes_dir) else []:
        p = os.path.join(recipes_dir, cat, name_or_path, "recipe")
        if os.path.isfile(p):
            return Recipe(p)
    die(f"no recipe called {name_or_path!r} in {recipes_dir}")
