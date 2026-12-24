from __future__ import annotations

import ast
import ctypes
import hashlib
import importlib
import json
import os
from pathlib import Path
import random
import re
import signal
import subprocess
import sys
import threading
import time
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

AI_TRAILER_RE = re.compile(
    r"co-authored-by\s*:.*(copilot|claude|anthropic|openai|codex|cursor|gemini|windsurf|aider|chatgpt|bot\b)",
    re.IGNORECASE,
)


# ------------------------------------------------------------------------------
# Utilities: Timeout, Expected Benchmarks, AST Inspection, Git Telemetry
# ------------------------------------------------------------------------------


class TestTimeoutError(TimeoutError):
    pass


def run_with_timeout(fn: Callable[[], Any], timeout_sec: float) -> tuple[Any, float]:
    """Run fn() with a hard timeout and return (result, elapsed_seconds)."""
    start = time.perf_counter()

    if hasattr(signal, "SIGALRM") and hasattr(signal, "setitimer"):
        def _handler(_signum: int, _frame: Any) -> None:
            raise TestTimeoutError(f"Exceeded time limit ({timeout_sec:.2f}s)")

        old_handler = signal.signal(signal.SIGALRM, _handler)
        signal.setitimer(signal.ITIMER_REAL, timeout_sec)
        try:
            res = fn()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0.0)
            signal.signal(signal.SIGALRM, old_handler)
        return res, time.perf_counter() - start

    box: dict[str, Any] = {}

    def _target() -> None:
        try:
            box["result"] = fn()
        except BaseException as exc:  # noqa: BLE001
            box["error"] = exc

    t = threading.Thread(target=_target, daemon=True)
    t.start()
    t.join(timeout_sec)
    if t.is_alive():
        raise TestTimeoutError(f"Exceeded time limit ({timeout_sec:.2f}s)")
    if "error" in box:
        raise box["error"]
    return box.get("result"), time.perf_counter() - start


def expected_experiment_values(student_id: str) -> dict[str, int]:
    """Independent copy of personalized benchmark observations & predictions."""
    cleaned = str(student_id).strip()
    digest = int(hashlib.sha256(cleaned.encode("utf-8")).hexdigest(), 16)
    p_exp = 7 + (digest % 3)
    n_geo = 2 ** p_exp
    c = [4, 8, 10][(digest >> 4) % 3]
    m = 12 + ((digest >> 8) % 5)
    n_sort = 40 + ((digest >> 12) % 5) * 10
    k_shift = 5 + ((digest >> 16) % 15)

    return {
        # Part 1: Observed from python benchmark.py
        "geo_total_copies": n_geo - 1,
        "arith_total_copies": c * m * (m - 1) // 2,
        "insertion_best_comps": n_sort - 1,
        "insertion_worst_shifts": n_sort * (n_sort - 1) // 2,
        "insert_k_shifts": n_sort - k_shift,
        # Part 2: Scaling predictions for doubled inputs (not run by benchmark.py)
        "predict_geo_copies_2n": 2 * n_geo - 1,
        "predict_arith_copies_2n": c * (2 * m) * (2 * m - 1) // 2,
        "predict_insertion_worst_shifts_2n": (2 * n_sort) * (2 * n_sort - 1) // 2,
        "predict_insert_k_shifts_2n": 2 * n_sort - k_shift,
    }


def parse_experiment_metrics(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r"^\s*[-*]\s*`?([a-zA-Z0-9_]+)`?\s*=\s*(.+?)\s*$", line)
        if m:
            key = m.group(1).strip()
            val = m.group(2).strip().strip("`").strip()
            found[key] = val
    return found


def inspect_algorithms_ast(file_path: Path) -> dict[str, Any]:
    tree = ast.parse(file_path.read_text(encoding="utf-8"))
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}

    p3 = funcs.get("sort_records_insertion")
    p3_uses_builtin_sort = False
    if p3 is not None:
        for node in ast.walk(p3):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id == "sorted":
                    p3_uses_builtin_sort = True
                if isinstance(node.func, ast.Attribute) and node.func.attr == "sort":
                    p3_uses_builtin_sort = True

    da_cls = classes.get("DynamicArray")
    da_uses_list_literal = False
    if da_cls is not None:
        for node in ast.walk(da_cls):
            if isinstance(node, ast.List):
                da_uses_list_literal = True
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "list":
                da_uses_list_literal = True

    return {
        "p3_uses_builtin_sort": p3_uses_builtin_sort,
        "da_uses_list_literal": da_uses_list_literal,
    }


def git_output(args: list[str]) -> str:
    try:
        return subprocess.check_output(
            ["git", *args],
            cwd=str(ROOT),
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", errors="replace").strip()
    except Exception:
        return ""


def git_commit_count(file_path: str | None = None) -> int:
    args = ["rev-list", "--count", "HEAD"]
    if file_path:
        args += ["--", file_path]
    out = git_output(args)
    return int(out) if out.isdigit() else 0


def collect_git_telemetry() -> dict[str, Any]:
    raw_ts = git_output(["log", "--reverse", "--format=%ct"])
    timestamps = [int(line) for line in raw_ts.splitlines() if line.strip().isdigit()]
    student_ts = timestamps[1:] if len(timestamps) > 1 else []

    if len(student_ts) >= 2:
        commit_span_sec = student_ts[-1] - student_ts[0]
        gaps = [b - a for a, b in zip(student_ts, student_ts[1:])]
        min_commit_gap_sec = min(gaps)
    else:
        commit_span_sec = 0
        min_commit_gap_sec = 0

    raw_msgs = git_output(["log", "--format=%B"])
    ai_trailers = bool(AI_TRAILER_RE.search(raw_msgs))
    return {
        "commit_span_sec": commit_span_sec,
        "min_commit_gap_sec": min_commit_gap_sec,
        "ai_trailers": ai_trailers,
    }


_PRESERVED_NAMES = {
    "make_grid",
    "DynamicArray",
    "sort_records_insertion",
    "__init__",
    "__len__",
    "__getitem__",
    "_make_array",
    "_resize",
    "append",
    "insert",
    "pop",
    "ctypes",
    "py_object",
    "IndexError",
    "len",
    "range",
    "int",
    "bool",
    "list",
    "tuple",
    "True",
    "False",
    "None",
    "self",
}


class _ASTNormalizer(ast.NodeTransformer):
    def __init__(self) -> None:
        self._map: dict[str, str] = {}

    def _alias(self, name: str) -> str:
        if name in _PRESERVED_NAMES:
            return name
        if name not in self._map:
            self._map[name] = f"v{len(self._map)}"
        return self._map[name]

    def _strip_docstring(self, body: list[ast.stmt]) -> list[ast.stmt]:
        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            return body[1:]
        return body

    def visit_Module(self, node: ast.Module) -> ast.AST:
        node.body = [
            stmt for stmt in self._strip_docstring(node.body)
            if not isinstance(stmt, (ast.Import, ast.ImportFrom))
        ]
        self.generic_visit(node)
        return node

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.AST:
        node.body = self._strip_docstring(node.body)
        self.generic_visit(node)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
        prev_map = self._map
        self._map = {}
        node.body = self._strip_docstring(node.body)
        node.returns = None
        self.generic_visit(node)
        self._map = prev_map
        return node

    def visit_arg(self, node: ast.arg) -> ast.AST:
        node.arg = self._alias(node.arg)
        node.annotation = None
        return node

    def visit_Name(self, node: ast.Name) -> ast.AST:
        node.id = self._alias(node.id)
        return node


def compute_ast_hash(file_path: Path) -> str:
    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        normalized = _ASTNormalizer().visit(tree)
        dumped = ast.dump(normalized, include_attributes=False)
        return hashlib.sha256(dumped.encode("utf-8")).hexdigest()[:16]
    except Exception:
        return "PARSE_ERROR"


# ------------------------------------------------------------------------------
# Main Grading Pipeline
# ------------------------------------------------------------------------------


def main() -> None:
    results: list[tuple[str, int, int, str]] = []
    breakdown = {
        "student_info": 0,
        "reflection": 0,
        "problem_1": 0,
        "problem_2": 0,
        "problem_3": 0,
        "git_audit": 0,
    }

    # 1. Check student.json (1 pt)
    student_id = "UNKNOWN"
    full_name = "UNKNOWN"
    student_valid = False
    try:
        data = json.loads((ROOT / "student.json").read_text(encoding="utf-8"))
        student_id = str(data.get("student_id", "")).strip()
        full_name = str(data.get("full_name", "")).strip()
        if (
            student_id
            and "REPLACE" not in student_id
            and full_name
            and "REPLACE" not in full_name
        ):
            student_valid = True
            breakdown["student_info"] = 1
            results.append(("Student Info (`student.json`)", 1, 1, "Pass"))
        else:
            results.append(("Student Info (`student.json`)", 0, 1, "Placeholder not updated"))
    except Exception as exc:
        results.append(("Student Info (`student.json`)", 0, 1, f"Invalid JSON: {exc}"))

    # 2. Check experiment.md (2 pts: 1 pt Part 1 observations + 1 pt Part 2 scaling predictions)
    exp_path = ROOT / "experiment.md"
    if not exp_path.exists():
        results.append(("Benchmark Observations (`experiment.md`)", 0, 1, "experiment.md missing"))
        results.append(("Scaling Predictions (`experiment.md`)", 0, 1, "experiment.md missing"))
    elif not student_valid:
        results.append(("Benchmark Observations (`experiment.md`)", 0, 1, "Update student.json first"))
        results.append(("Scaling Predictions (`experiment.md`)", 0, 1, "Update student.json first"))
    else:
        exp_text = exp_path.read_text(encoding="utf-8")
        exp = expected_experiment_values(student_id)
        parsed = parse_experiment_metrics(exp_text)

        def _check_int_keys(keys: list[str]) -> list[str]:
            bad = []
            for key in keys:
                raw_val = parsed.get(key, "").replace(",", "").replace("_", "").strip()
                if not raw_val.isdigit() or int(raw_val) != exp[key]:
                    bad.append(key)
            return bad

        # 2A: Part 1 Observed values (1 pt)
        obs_bad = _check_int_keys([
            "geo_total_copies",
            "arith_total_copies",
            "insertion_best_comps",
            "insertion_worst_shifts",
            "insert_k_shifts",
        ])
        if not obs_bad:
            breakdown["reflection"] += 1
            results.append(("Benchmark Observations (`experiment.md`)", 1, 1, "Pass (5/5 verified)"))
        else:
            results.append((
                "Benchmark Observations (`experiment.md`)",
                0,
                1,
                f"Mismatch/TODO: {', '.join(obs_bad)}",
            ))

        # 2B: Part 2 Scaling predictions (1 pt)
        pred_bad = _check_int_keys([
            "predict_geo_copies_2n",
            "predict_arith_copies_2n",
            "predict_insertion_worst_shifts_2n",
            "predict_insert_k_shifts_2n",
        ])
        if not pred_bad:
            breakdown["reflection"] += 1
            results.append(("Scaling Predictions (`experiment.md`)", 1, 1, "Pass (4/4 verified)"))
        else:
            results.append((
                "Scaling Predictions (`experiment.md`)",
                0,
                1,
                f"Mismatch/TODO: {', '.join(pred_bad)}",
            ))

    # 3. Safe import & AST inspect algorithms.py
    algo_path = ROOT / "algorithms.py"
    algo_mod = None
    algo_import_err = ""
    ast_info: dict[str, Any] = {}
    try:
        ast_info = inspect_algorithms_ast(algo_path)
        algo_mod = importlib.import_module("algorithms")
    except Exception as exc:
        algo_import_err = f"{type(exc).__name__}: {exc}"

    if algo_mod is None:
        for label in [
            "P1: `make_grid` & `DynamicArray` Core",
            "P1: `DynamicArray` ctypes & O(1)* Append",
            "P2: `DynamicArray` Neg-Index, `insert` & `pop`",
            "P2: `DynamicArray` Shrinking & Speed",
            "P3: `sort_records_insertion` Stability & Correctness",
            "P3: `sort_records_insertion` O(n) Nearly-Sorted",
        ]:
            results.append((label, 0, 1, f"Import error: {algo_import_err}"))
    else:
        rng = random.Random(20260303)

        # ---- Problem 1 (Commit 3): make_grid + DynamicArray core (2 pts) ----
        p1_correct = False
        try:
            def _test_p1_correct() -> None:
                # make_grid checks
                assert algo_mod.make_grid(0, 4) == []
                assert algo_mod.make_grid(3, 0) == [[], [], []]
                g = algo_mod.make_grid(3, 4, 0)
                assert g == [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
                g[0][1] = 99
                assert g[1][1] == 0 and g[2][1] == 0, "Row aliasing detected in make_grid!"
                g2 = algo_mod.make_grid(2, 2, "x")
                assert g2 == [["x", "x"], ["x", "x"]]
                assert g2[0] is not g2[1], "Rows share the same list object!"

                # DynamicArray core checks
                da = algo_mod.DynamicArray()
                assert len(da) == 0 and da._capacity == 1
                for i in range(1, 18):
                    da.append(i * 10)
                    assert len(da) == i
                assert da._capacity == 32, f"Expected capacity 32 after 17 appends, got {da._capacity}"
                for i in range(17):
                    assert da[i] == (i + 1) * 10

                # Out-of-bounds IndexError (positive)
                try:
                    _ = da[17]
                    raise AssertionError("Expected IndexError for da[17]")
                except IndexError:
                    pass

            run_with_timeout(_test_p1_correct, 2.0)
            p1_correct = True
            breakdown["problem_1"] += 1
            results.append(("P1: `make_grid` & `DynamicArray` Core", 1, 1, "Pass"))
        except Exception as exc:
            results.append(("P1: `make_grid` & `DynamicArray` Core", 0, 1, f"{type(exc).__name__}: {exc}"))

        if not p1_correct:
            results.append(("P1: `DynamicArray` ctypes & O(1)* Append", 0, 1, "Skipped (core failed)"))
        elif ast_info.get("da_uses_list_literal"):
            results.append(("P1: `DynamicArray` ctypes & O(1)* Append", 0, 1, "Disallowed: do not use Python list inside DynamicArray"))
        else:
            try:
                def _test_p1_perf() -> None:
                    da = algo_mod.DynamicArray()
                    assert isinstance(da._A, ctypes.Array), "self._A must be a ctypes.Array"
                    seen_caps = [da._capacity]
                    for i in range(50_000):
                        da.append(i)
                        if da._capacity != seen_caps[-1]:
                            seen_caps.append(da._capacity)
                    assert isinstance(da._A, ctypes.Array), "self._A must remain a ctypes.Array after resize"
                    assert seen_caps == [2 ** k for k in range(17)], f"Unexpected capacity sequence: {seen_caps[:8]}..."
                    assert len(da) == 50_000 and da[0] == 0 and da[49_999] == 49_999

                _, elapsed = run_with_timeout(_test_p1_perf, 2.0)
                if elapsed <= 0.8:
                    breakdown["problem_1"] += 1
                    results.append(("P1: `DynamicArray` ctypes & O(1)* Append", 1, 1, f"Pass ({elapsed * 1000:.1f} ms)"))
                else:
                    results.append(("P1: `DynamicArray` ctypes & O(1)* Append", 0, 1, f"Too slow ({elapsed:.2f}s > 0.80s)"))
            except Exception as exc:
                results.append(("P1: `DynamicArray` ctypes & O(1)* Append", 0, 1, f"{type(exc).__name__}: {exc}"))

        # ---- Problem 2 (Commit 4): DynamicArray neg-index, insert, pop + shrink (2 pts) ----
        p2_correct = False
        try:
            def _test_p2_correct() -> None:
                da = algo_mod.DynamicArray()
                # Empty pop -> IndexError
                try:
                    da.pop()
                    raise AssertionError("Expected IndexError when popping empty DynamicArray")
                except IndexError:
                    pass

                # Insert at end, front, middle
                da.insert(0, "B")          # ["B"]
                da.insert(0, "A")          # ["A", "B"]
                da.insert(2, "D")          # ["A", "B", "D"]
                da.insert(2, "C")          # ["A", "B", "C", "D"]
                assert [da[i] for i in range(len(da))] == ["A", "B", "C", "D"]

                # Negative indexing
                assert da[-1] == "D" and da[-2] == "C" and da[-4] == "A"
                for bad_idx in [-5, 4, 10]:
                    try:
                        _ = da[bad_idx]
                        raise AssertionError(f"Expected IndexError for index {bad_idx}")
                    except IndexError:
                        pass

                # Invalid insert indices
                for bad_k in [-1, 5]:
                    try:
                        da.insert(bad_k, "Z")
                        raise AssertionError(f"Expected IndexError for insert({bad_k}, ...)")
                    except IndexError:
                        pass

                # Randomized cross-check against Python list
                ref: list[int] = []
                da2 = algo_mod.DynamicArray()
                for _ in range(250):
                    op = rng.choice(["append", "insert", "pop"])
                    if op == "append" or not ref:
                        v = rng.randint(-100, 100)
                        ref.append(v)
                        da2.append(v)
                    elif op == "insert":
                        k = rng.randint(0, len(ref))
                        v = rng.randint(-100, 100)
                        ref.insert(k, v)
                        da2.insert(k, v)
                    else:
                        assert da2.pop() == ref.pop()
                    assert len(da2) == len(ref)
                    if ref:
                        assert da2[0] == ref[0] and da2[-1] == ref[-1]
                assert [da2[i] for i in range(len(da2))] == ref

            run_with_timeout(_test_p2_correct, 2.0)
            p2_correct = True
            breakdown["problem_2"] += 1
            results.append(("P2: `DynamicArray` Neg-Index, `insert` & `pop`", 1, 1, "Pass"))
        except Exception as exc:
            results.append(("P2: `DynamicArray` Neg-Index, `insert` & `pop`", 0, 1, f"{type(exc).__name__}: {exc}"))

        if not p2_correct:
            results.append(("P2: `DynamicArray` Shrinking & Speed", 0, 1, "Skipped (correctness failed)"))
        elif ast_info.get("da_uses_list_literal"):
            results.append(("P2: `DynamicArray` Shrinking & Speed", 0, 1, "Disallowed: do not use Python list inside DynamicArray"))
        else:
            try:
                def _test_p2_shrink_perf() -> None:
                    da = algo_mod.DynamicArray()
                    for i in range(2048):
                        da.append(i)
                    assert da._capacity == 2048

                    # Pop down to 512 (exactly 1/4) -> should NOT shrink yet (rule: < capacity // 4)
                    while len(da) > 512:
                        da.pop()
                    assert da._capacity == 2048, f"Shrank too early at n=512: cap={da._capacity}"

                    # One more pop -> n = 511 < 512 -> MUST shrink to 1024!
                    da.pop()
                    assert da._capacity == 1024, f"Expected shrink to 1024 at n=511, got {da._capacity}"

                    # Drain further down to 10 items -> capacity must shrink smoothly
                    while len(da) > 10:
                        da.pop()
                    assert da._capacity <= 64, f"Capacity failed to shrink when drained to n=10: cap={da._capacity}"
                    assert da._capacity >= len(da)

                    # High-volume append + pop amortized check
                    da3 = algo_mod.DynamicArray()
                    for i in range(20_000):
                        da3.append(i)
                    for _ in range(20_000):
                        da3.pop()
                    assert len(da3) == 0

                _, elapsed = run_with_timeout(_test_p2_shrink_perf, 2.0)
                if elapsed <= 0.8:
                    breakdown["problem_2"] += 1
                    results.append(("P2: `DynamicArray` Shrinking & Speed", 1, 1, f"Pass ({elapsed * 1000:.1f} ms)"))
                else:
                    results.append(("P2: `DynamicArray` Shrinking & Speed", 0, 1, f"Too slow ({elapsed:.2f}s > 0.80s)"))
            except Exception as exc:
                results.append(("P2: `DynamicArray` Shrinking & Speed", 0, 1, f"{type(exc).__name__}: {exc}"))

        # ---- Problem 3 (Commit 5): sort_records_insertion (2 pts) ----
        p3_correct = False
        try:
            def _test_p3_correct() -> None:
                # Empty & single
                empty: list[tuple[Any, ...]] = []
                ret = algo_mod.sort_records_insertion(empty)
                assert ret is None and empty == []

                one = [(42, "only")]
                algo_mod.sort_records_insertion(one)
                assert one == [(42, "only")]

                # Stability check (equal keys MUST preserve original order)
                recs = [(85, "Ann"), (70, "Bob"), (85, "Cat"), (70, "Dan"), (85, "Eve"), (60, "Fay")]
                orig_id = id(recs)
                ret = algo_mod.sort_records_insertion(recs, key_index=0)
                assert ret is None, "sort_records_insertion must sort in-place and return None"
                assert id(recs) == orig_id
                assert recs == [
                    (60, "Fay"),
                    (70, "Bob"),
                    (70, "Dan"),
                    (85, "Ann"),
                    (85, "Cat"),
                    (85, "Eve"),
                ], f"Stability or order failed: {recs}"

                # Custom key_index = 1 with negative numbers
                recs2 = [("c", -5, 1), ("a", 10, 2), ("b", -5, 3), ("d", 0, 4), ("e", 10, 5)]
                algo_mod.sort_records_insertion(recs2, key_index=1)
                assert recs2 == [("c", -5, 1), ("b", -5, 3), ("d", 0, 4), ("a", 10, 2), ("e", 10, 5)]

                # Randomized stability checks vs Python's Timsort (stable)
                for _ in range(30):
                    n = rng.randint(0, 60)
                    arr = [(rng.randint(-10, 10), f"id_{idx}", rng.randint(0, 5)) for idx in range(n)]
                    expected = sorted(arr, key=lambda x: x[0])
                    algo_mod.sort_records_insertion(arr, key_index=0)
                    assert arr == expected, "Mismatch against stable sort"

            run_with_timeout(_test_p3_correct, 2.0)
            p3_correct = True
            breakdown["problem_3"] += 1
            results.append(("P3: `sort_records_insertion` Stability & Correctness", 1, 1, "Pass"))
        except Exception as exc:
            results.append(("P3: `sort_records_insertion` Stability & Correctness", 0, 1, f"{type(exc).__name__}: {exc}"))

        if not p3_correct:
            results.append(("P3: `sort_records_insertion` O(n) Nearly-Sorted", 0, 1, "Skipped (correctness failed)"))
        elif ast_info.get("p3_uses_builtin_sort"):
            results.append(("P3: `sort_records_insertion` O(n) Nearly-Sorted", 0, 1, "Disallowed: do not use .sort() or sorted()"))
        else:
            try:
                n_nearly = 40_000
                nearly = [(i, i) for i in range(n_nearly)]
                # Introduce 200 small local inversions
                for pos in range(100, n_nearly - 10, 200):
                    nearly[pos], nearly[pos + 1] = nearly[pos + 1], nearly[pos]
                expected_nearly = sorted(nearly, key=lambda x: x[0])

                def _test_p3_perf() -> None:
                    algo_mod.sort_records_insertion(nearly, key_index=0)
                    assert nearly == expected_nearly

                _, elapsed = run_with_timeout(_test_p3_perf, 2.0)
                if elapsed <= 0.6:
                    breakdown["problem_3"] += 1
                    results.append(("P3: `sort_records_insertion` O(n) Nearly-Sorted", 1, 1, f"Pass ({elapsed * 1000:.1f} ms)"))
                else:
                    results.append(("P3: `sort_records_insertion` O(n) Nearly-Sorted", 0, 1, f"Too slow ({elapsed:.2f}s > 0.60s)"))
            except Exception as exc:
                results.append(("P3: `sort_records_insertion` O(n) Nearly-Sorted", 0, 1, f"{type(exc).__name__}: {exc}"))

    # 4. Incremental Commits Audit (1 pt)
    commit_count = git_commit_count()
    student_json_commits = git_commit_count("student.json")
    experiment_commits = git_commit_count("experiment.md")
    algo_commits = git_commit_count("algorithms.py")

    if (
        commit_count >= 6
        and student_json_commits >= 2
        and experiment_commits >= 2
        and algo_commits >= 4
    ):
        breakdown["git_audit"] = 1
        results.append((
            "Incremental Commits Audit",
            1,
            1,
            f"Pass ({commit_count} total; experiment.md: {experiment_commits - 1}, algorithms.py: {algo_commits - 1} edits)",
        ))
    else:
        reasons = []
        if commit_count < 6:
            reasons.append(f"total={commit_count} (need >=6)")
        if student_json_commits < 2:
            reasons.append("student.json not edited")
        if experiment_commits < 2:
            reasons.append("experiment.md not edited")
        if algo_commits < 4:
            reasons.append(f"algorithms.py edits={max(0, algo_commits - 1)} (need >=3)")
        results.append(("Incremental Commits Audit", 0, 1, "Failed: " + ", ".join(reasons)))

    total_score = sum(breakdown.values())

    # Build Markdown Scorecard for GitHub Actions Summary
    lines = [
        "## Algorithms and Data Structures — Assignment 3 Scorecard",
        f"**Student:** `{student_id}` — {full_name}",
        "",
        "| Rubric Item | Score | Status |",
        "| :--- | :---: | :--- |",
    ]
    for name, pts, max_pts, status in results:
        lines.append(f"| {name} | {pts} / {max_pts} | {status} |")
    lines.append(f"| **Total** | **{total_score} / 10** | |")

    (ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    telemetry = collect_git_telemetry()
    ast_hash = compute_ast_hash(algo_path)

    payload = {
        "assignment": "assignment-3",
        "student_id": student_id,
        "full_name": full_name,
        "github_user": os.environ.get("GITHUB_ACTOR", "unknown"),
        "repo_url": f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}",
        "commits": commit_count,
        "score": total_score,
        "breakdown": breakdown,
        "commit_span_sec": telemetry["commit_span_sec"],
        "min_commit_gap_sec": telemetry["min_commit_gap_sec"],
        "ai_trailers": telemetry["ai_trailers"],
        "ast_hash": ast_hash,
        "integrity_hash": os.environ.get("INTEGRITY_HASH", ""),
    }
    (ROOT / "payload.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    if total_score < 10:
        sys.exit(1)


if __name__ == "__main__":
    main()
