"""Static AST inventory of a Python package.

The inventory grounds the proposal step: a feature spec is only accepted if
the symbols it extends (its *anchors*) exist at the base commit, and the
public names it introduces (its *novelty probes*) do not. It is also written
to ``tasks/repo_inventory.json`` so you can see what the factory saw.
"""

from __future__ import annotations

import ast
from dataclasses import asdict
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path


@dataclass
class ClassInfo:
    name: str
    bases: list[str]
    methods: dict[str, list[str]] = field(default_factory=dict)  # name -> kwargs


@dataclass
class ModuleInfo:
    path: str
    lines: int
    functions: dict[str, list[str]] = field(default_factory=dict)
    classes: dict[str, ClassInfo] = field(default_factory=dict)
    imports: list[str] = field(default_factory=list)


@dataclass
class Inventory:
    package: str
    modules: dict[str, ModuleInfo]
    public_api: list[str]
    identifiers: set[str]
    string_literals: set[str]
    test_files: list[str]
    test_count_estimate: int

    def has_symbol(self, dotted: str) -> bool:
        """``"Group.get_command"`` or ``"echo"``. Searches every module."""
        parts = dotted.split(".")
        for mod in self.modules.values():
            if len(parts) == 1:
                if parts[0] in mod.functions or parts[0] in mod.classes:
                    return True
            elif len(parts) == 2 and parts[0] in mod.classes:
                if parts[1] in mod.classes[parts[0]].methods:
                    return True
        if dotted.startswith("Context.") and dotted.split(".")[1] in self.identifiers:
            return True  # attributes such as Context.default_map
        return False

    def mentions(self, probe: str) -> bool:
        """True if ``probe`` occurs as an identifier, a keyword argument, an
        import or a public name anywhere in the package source.
        """
        if probe in self.identifiers or probe in self.public_api:
            return True
        return any(probe == imp or imp.startswith(probe + ".")
                   for m in self.modules.values() for imp in m.imports)

    def to_json(self) -> dict:
        return {
            "package": self.package,
            "public_api": self.public_api,
            "test_files": self.test_files,
            "test_count_estimate": self.test_count_estimate,
            "modules": {k: asdict(v) for k, v in self.modules.items()},
        }


def _kwargs(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    a = fn.args
    names = [x.arg for x in a.args + a.kwonlyargs]
    return [n for n in names if n not in ("self", "cls")]


def scan_package(src_dir: Path, tests_dir: Path | None = None) -> Inventory:
    modules: dict[str, ModuleInfo] = {}
    identifiers: set[str] = set()
    literals: set[str] = set()
    public: list[str] = []

    for path in sorted(src_dir.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        info = ModuleInfo(path=str(path.relative_to(src_dir.parent)),
                          lines=len(path.read_text(encoding="utf-8").splitlines()))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                info.functions[node.name] = _kwargs(node)
            elif isinstance(node, ast.ClassDef):
                ci = ClassInfo(node.name, [ast.unparse(b) for b in node.bases])
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        ci.methods[item.name] = _kwargs(item)
                info.classes[node.name] = ci
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                identifiers.add(node.id)
            elif isinstance(node, ast.Attribute):
                identifiers.add(node.attr)
            elif isinstance(node, ast.arg):
                identifiers.add(node.arg)
            elif isinstance(node, ast.keyword) and node.arg:
                identifiers.add(node.arg)
            elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                identifiers.add(node.name)
            elif isinstance(node, ast.Import):
                info.imports += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                info.imports.append(node.module)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if len(node.value) < 80:
                    literals.add(node.value)
        if path.name == "__init__.py" and path.parent == src_dir:
            for node in tree.body:
                if isinstance(node, ast.ImportFrom):
                    public += [a.asname or a.name for a in node.names]
        modules[info.path] = info

    test_files: list[str] = []
    count = 0
    if tests_dir is not None and tests_dir.exists():
        for t in sorted(tests_dir.rglob("test_*.py")):
            test_files.append(str(t.relative_to(tests_dir.parent)))
            tree = ast.parse(t.read_text(encoding="utf-8"))
            count += sum(
                1 for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                and n.name.startswith("test")
            )

    return Inventory(
        package=src_dir.name,
        modules=modules,
        public_api=sorted(set(public)),
        identifiers=identifiers,
        string_literals=literals,
        test_files=test_files,
        test_count_estimate=count,
    )
