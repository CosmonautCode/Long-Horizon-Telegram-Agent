"""House-style rules from AGENTS.md, checked on every module under ``app/``."""

from __future__ import annotations

import ast
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"
MODULES = sorted(APP.rglob("*.py"))
DATA_LAYER = ("app.foundation.database_service", "app.foundation.common_service", "app.config")
SHARED = {"database_service", "common_service"}  # any service may import these, functions too
ROOT_FILES = {"__init__.py", "config.py", "main.py"}
GROUPS = {"foundation", "agent", "messaging", "mind", "insight"}
MAX_LINES = 250


def _name(path: Path) -> str:
    parts = path.relative_to(APP.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _imports(tree: ast.Module) -> list[tuple[ast.stmt, str]]:
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.append((node, node.module))
        elif isinstance(node, ast.Import):
            found.extend((node, alias.name) for alias in node.names)
    return found


def _domain(module: str) -> str | None:
    """The service a module belongs to: ``app.<group>.<name>_service...``."""
    parts = module.split(".")
    return parts[2] if len(parts) > 2 and parts[2].endswith("_service") else None


def _package(module: str) -> str:
    return ".".join(module.split(".")[:3])


def _violations() -> list[str]:
    problems: list[str] = []
    for path in MODULES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        here, own_domain = _name(path), _domain(_name(path))
        top_level = {id(node) for node in tree.body}
        if not any(
            isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "__all__" for t in n.targets)
            or isinstance(n, ast.AnnAssign)
            and getattr(n.target, "id", "") == "__all__"
            for n in tree.body
        ):
            problems.append(f"{here}: no __all__")
        if len(path.read_text(encoding="utf-8").splitlines()) > MAX_LINES:
            problems.append(f"{here}: more than {MAX_LINES} lines")
        for node, target in _imports(tree):
            where = f"{here}:{node.lineno}"
            if id(node) not in top_level:
                problems.append(f"{where}: import inside a function or block ({target})")
            if not target.startswith("app."):
                continue
            other = _domain(target)
            if here.startswith(DATA_LAYER) and other and other not in SHARED:
                if ".models" not in target:  # pure schemas of a domain are data too
                    problems.append(f"{where}: data layer imports a service ({target})")
            if (
                not here.startswith("app.api")
                and here != "app.main"
                and target.startswith(("app.api", "app.main"))
            ):
                problems.append(f"{where}: upward import of the API layer ({target})")
            if other and other != own_domain and ".functions" in target:
                if other not in SHARED:
                    problems.append(f"{where}: imports another domain's functions ({target})")
            if here.endswith(".service") and isinstance(node, ast.ImportFrom):
                if target.startswith(f"{_package(here)}.functions."):
                    problems.append(f"{where}: facade imports a function symbol ({target})")
            if own_domain == "telegram_service" and other == "conversation_service":
                problems.append(f"{where}: telegram adapter imports conversation ({target})")
    return problems


def test_architecture_has_no_upward_or_function_level_imports():
    assert _violations() == []


def test_only_config_and_main_live_at_the_root_of_app():
    loose = sorted(p.name for p in APP.glob("*.py") if p.name not in ROOT_FILES)
    assert loose == []


def test_every_service_lives_in_a_group_folder():
    services = {p.relative_to(APP).parts for p in APP.glob("**/*_service") if p.is_dir()}
    assert services and all(len(parts) == 2 and parts[0] in GROUPS for parts in services)
