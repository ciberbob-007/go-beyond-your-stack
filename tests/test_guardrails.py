"""Checks the demo can keep: literal SQL, no secrets, a cheap gap, and a safe page.

The learning-path order check waits until app.path exists. The HTTP timeout
check waits until app/ actually calls a client. Both fail in CI the moment
that code lands without the guard.
"""

from __future__ import annotations

import ast
import re
import time
from pathlib import Path

import pytest

from app.db import load_skills
from app.gap import gap_for

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
TEMPLATES = APP / "templates"
HTTP_IMPORTS = {"httpx", "requests", "openai", "anthropic"}
HTTP_CALLS = {"get", "post", "put", "patch", "delete", "request", "urlopen", "stream"}
SECRET = re.compile(
    r"(sk-[A-Za-z0-9_\-]{12,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,})"
)


def _app_sources() -> list[tuple[Path, str]]:
    return [(path, path.read_text()) for path in sorted(APP.rglob("*.py"))]


def _sql_risks(tree: ast.AST) -> list[str]:
    risks: list[str] = []

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self.strings: dict[str, str] = {}

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            previous = self.strings
            self.strings = dict(previous)
            self.generic_visit(node)
            self.strings = previous

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Assign(self, node: ast.Assign) -> None:
            if (
                len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
            ):
                self.strings[node.targets[0].id] = node.value.value
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call) -> None:
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr in {"execute", "executemany", "executescript"}:
                risks.extend(self._query_risk(node))
            self.generic_visit(node)

        def _query_risk(self, node: ast.Call) -> list[str]:
            if not node.args:
                return ["SQL call is missing its query"]
            query = node.args[0]
            if isinstance(query, ast.Constant) and isinstance(query.value, str):
                return []
            if isinstance(query, ast.Name) and query.id in self.strings:
                return []
            return [f"SQL at line {query.lineno} is not a literal"]

    Visitor().visit(tree)
    return risks


def _http_calls_without_timeout(tree: ast.AST) -> list[int]:
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    if not imported & HTTP_IMPORTS and "urllib" not in imported:
        return []
    missing = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr not in HTTP_CALLS:
            continue
        if any(keyword.arg == "timeout" for keyword in node.keywords):
            continue
        missing.append(node.lineno)
    return missing


def test_sql_queries_stay_literal():
    problems = []
    for path, source in _app_sources():
        for risk in _sql_risks(ast.parse(source)):
            problems.append(f"{path.relative_to(ROOT)}: {risk}")
    assert problems == []


def test_detector_rejects_an_interpolated_query():
    tree = ast.parse('def run(connection, name):\n    connection.execute(f"SELECT {name}")\n')
    assert _sql_risks(tree)


def test_templates_escape_text():
    for path in TEMPLATES.glob("*.html"):
        text = path.read_text()
        assert "|safe" not in text
        assert "autoescape false" not in text


def test_app_source_has_no_secret_literal():
    for path, source in _app_sources():
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert SECRET.search(node.value) is None, f"{path.name}:{node.lineno}"
    assert ".env" in (ROOT / ".gitignore").read_text()


def test_outbound_calls_set_a_timeout():
    for path, source in _app_sources():
        missing = _http_calls_without_timeout(ast.parse(source))
        assert missing == [], f"{path.relative_to(ROOT)} missing timeout at {missing}"


def test_gap_on_the_full_graph_stays_cheap():
    skills = load_skills()
    assert len(skills) <= 500
    started = time.perf_counter()
    gap_for("Learn Python FastAPI PostgreSQL Docker REST API", skills, {}, set(), set())
    assert time.perf_counter() - started < 1


def test_progress_table_is_one_row_per_skill():
    source = (APP / "db.py").read_text()
    for name in ("progress", "path_progress", "step_progress"):
        marker = f"CREATE TABLE IF NOT EXISTS {name}"
        if marker not in source and f"CREATE TABLE {name}" not in source:
            continue
        start = source.find(name)
        body = source[start:source.find(");", start)]
        assert "PRIMARY KEY (profile_id, skill_id)" in body


def test_learning_path_puts_parents_first():
    learning_path = pytest.importorskip("app.path").learning_path
    skills = load_skills()
    gap = gap_for("Learn Nest.js", skills, {}, set(), set())
    steps = learning_path(gap, {})
    position = {step["id"]: index for index, step in enumerate(steps)}
    parent_of = {skill["id"]: skill["parent_id"] for skill in skills}
    for step in steps:
        parent_id = parent_of[step["id"]]
        if parent_id in position:
            assert position[parent_id] < position[step["id"]]
