from __future__ import annotations

from array import array
import hashlib
import json
import sys
import time
from pathlib import Path


def get_experiment_params(student_id: str) -> dict[str, int]:
    """Generate deterministic benchmark parameters personalized to student_id.

    Do NOT modify this function. The autograder uses the same formula
    with the student_id from student.json to verify your observations & predictions.
    """
    cleaned = str(student_id).strip()
    digest = int(hashlib.sha256(cleaned.encode("utf-8")).hexdigest(), 16)
    p_exp = 7 + (digest % 3)                           # 7, 8, or 9 -> n_geo in {128, 256, 512}
    arith_step = [4, 8, 10][(digest >> 4) % 3]         # fixed increment c in {4, 8, 10}
    arith_blocks = 12 + ((digest >> 8) % 5)            # m in {12..16}
    n_sort = 40 + ((digest >> 12) % 5) * 10            # n_sort in {40, 50, 60, 70, 80}
    k_shift = 5 + ((digest >> 16) % 15)                # k_shift in {5..19} (< n_sort)
    return {
        "p_exp": p_exp,
        "n_geo": 2 ** p_exp,
        "arith_step": arith_step,
        "arith_blocks": arith_blocks,
        "n_arith": arith_blocks * arith_step,
        "n_sort": n_sort,
        "k_shift": k_shift,
    }


def _sim_geometric_copies(n: int) -> tuple[int, int]:
    """Start at capacity 1; double capacity when full. Return (total_copies, final_cap)."""
    cap = 1
    size = 0
    copies = 0
    for _ in range(n):
        if size == cap:
            copies += size
            cap *= 2
        size += 1
    return copies, cap


def _sim_arithmetic_copies(n: int, step: int) -> tuple[int, int]:
    """Start at capacity `step`; add `step` slots when full. Return (total_copies, final_cap)."""
    cap = step
    size = 0
    copies = 0
    for _ in range(n):
        if size == cap:
            copies += size
            cap += step
        size += 1
    return copies, cap


def _count_insertion_sort(arr: list[int]) -> tuple[int, int]:
    """Run Insertion Sort on a copy of arr and return (comparisons, shifts)."""
    a = list(arr)
    comps = 0
    shifts = 0
    for k in range(1, len(a)):
        cur = a[k]
        j = k
        while j > 0:
            comps += 1
            if a[j - 1] > cur:
                a[j] = a[j - 1]
                shifts += 1
                j -= 1
            else:
                break
        a[j] = cur
    return comps, shifts


def _count_insert_shifts(n: int, k: int) -> int:
    """Count how many elements shift right when inserting at index k in a list of length n."""
    arr = list(range(n)) + [None]
    shifts = 0
    for j in range(n, k, -1):
        arr[j] = arr[j - 1]
        shifts += 1
    arr[k] = -1
    return shifts


def run_benchmarks() -> None:
    student_file = Path(__file__).resolve().parent / "student.json"
    try:
        data = json.loads(student_file.read_text(encoding="utf-8"))
        student_id = str(data.get("student_id", "")).strip()
    except Exception as exc:
        print(f"Could not read student.json: {exc}")
        return

    if not student_id or "REPLACE" in student_id:
        print("Please update student.json with your real student_id first.")
        return

    p = get_experiment_params(student_id)
    n_geo = p["n_geo"]
    c = p["arith_step"]
    m = p["arith_blocks"]
    n_arith = p["n_arith"]
    n_sort = p["n_sort"]
    k_shift = p["k_shift"]

    print(f"=== Array-Based Sequences Benchmark Suite for Student ID: {student_id} ===")
    print("-" * 74)

    # Experiment A: Dynamic Array Growth — Geometric (x2) vs Arithmetic (+c)
    geo_copies, geo_cap = _sim_geometric_copies(n_geo)
    arith_copies, arith_cap = _sim_arithmetic_copies(n_arith, c)
    print(f"[Experiment A] Dynamic Array Resizing (Geometric x2 vs. Arithmetic +{c})")
    print(f"  Geometric (n = {n_geo}, start cap = 1, double when full):")
    print(f"    geo_total_copies   = {geo_copies:,}  (final cap = {geo_cap}, avg = {geo_copies / n_geo:.2f} copies/append)")
    print(f"  Arithmetic (n = {n_arith} = {m} * {c}, start cap = {c}, +{c} when full):")
    print(f"    arith_total_copies = {arith_copies:,}  (final cap = {arith_cap}, avg = {arith_copies / n_arith:.2f} copies/append)\n")

    # Experiment B: Insertion Sort Input Sensitivity
    best_comps, best_shifts = _count_insertion_sort(list(range(n_sort)))
    worst_comps, worst_shifts = _count_insertion_sort(list(range(n_sort, 0, -1)))
    print(f"[Experiment B] Insertion Sort Input Sensitivity (n = {n_sort})")
    print(f"  Best case (already sorted)  : insertion_best_comps   = {best_comps:,}  (shifts = {best_shifts})")
    print(f"  Worst case (reverse sorted) : insertion_worst_shifts = {worst_shifts:,}  (comps  = {worst_comps:,})\n")

    # Experiment C: Shifting & Hidden O(n^2) Sequence Traps
    shift_cnt = _count_insert_shifts(n_sort, k_shift)
    print("[Experiment C] Sequence Shifting & Hidden O(n^2) Traps")
    print(f"  Inserting at index k = {k_shift} into list of length n = {n_sort}:")
    print(f"    insert_k_shifts    = {shift_cnt:,}")

    # Live timing demos (for classroom observation — not graded in experiment.md)
    n_bench = 8_000
    t0 = time.perf_counter()
    a_list = []
    for i in range(n_bench):
        a_list.append(i)
    t_app = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    b_list = []
    for i in range(n_bench):
        b_list.insert(0, i)
    t_ins0 = (time.perf_counter() - t0) * 1000

    chars = ["A"] * 12_000
    t0 = time.perf_counter()
    s1 = ""
    for ch in chars:
        s1 = s1 + ch
    t_plus = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    s2 = "".join(chars)
    t_join = (time.perf_counter() - t0) * 1000
    assert len(s1) == len(s2)

    py_list = list(range(5_000))
    c_arr = array("i", range(5_000))
    list_ram = sys.getsizeof(py_list) + sum(sys.getsizeof(x) for x in py_list)
    arr_ram = sys.getsizeof(c_arr)

    print("\n  [Live Demo Timings & RAM — Observe Only]")
    print(f"    list.append() vs insert(0) (n={n_bench:,}) : {t_app:.2f} ms vs {t_ins0:.2f} ms ({t_ins0 / max(t_app, 1e-6):.1f}x slower)")
    print(f"    s = s + c     vs ''.join() (n=12,000): {t_plus:.2f} ms vs {t_join:.3f} ms ({t_plus / max(t_join, 1e-6):.1f}x slower)")
    print(f"    list w/ ints  vs array('i') (n=5,000): {list_ram:,} B vs {arr_ram:,} B ({arr_ram / list_ram * 100:.1f}% of list RAM)")
    print("-" * 74)
    print("Next step: Record the 5 Part 1 values in experiment.md, then mathematically")
    print("predict the 4 Part 2 values when the input size doubles:")
    print(f"  1. Geometric copies for 2 * n_geo = {2 * n_geo}")
    print(f"  2. Arithmetic (+{c}) copies for 2 * n_arith = {2 * n_arith} ({2 * m} blocks of {c})")
    print(f"  3. Insertion Sort worst-case shifts for 2 * n_sort = {2 * n_sort}")
    print(f"  4. insert(k={k_shift}, val) shifts for list of length 2 * n_sort = {2 * n_sort}")


if __name__ == "__main__":
    run_benchmarks()
