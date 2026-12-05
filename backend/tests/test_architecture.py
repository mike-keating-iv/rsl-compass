"""Guards the rule that the compliance engine never uses AI."""

import ast
from pathlib import Path

PACKAGE_ROOT = Path(__file__).parents[1]
ENGINE_DIR = PACKAGE_ROOT / "rsl_compass" / "engine"
FORBIDDEN = ("anthropic", "langfuse", "openai", "rsl_compass.ai")


def _imports(path: Path) -> set[str]:
    package = list(path.relative_to(PACKAGE_ROOT).with_suffix("").parts[:-1])
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - (node.level - 1)]
                module = ".".join(base + ([node.module] if node.module else []))
            else:
                module = node.module or ""
            names.add(module)
            names.update(f"{module}.{alias.name}" for alias in node.names)
    return names


def _forbidden(name: str) -> bool:
    return any(name == f or name.startswith(f + ".") for f in FORBIDDEN)


def test_engine_imports_no_ai() -> None:
    offenders = sorted(
        f"{path.name}: {name}"
        for path in ENGINE_DIR.rglob("*.py")
        for name in _imports(path)
        if _forbidden(name)
    )
    assert not offenders, f"engine/ must not import AI code: {offenders}"
