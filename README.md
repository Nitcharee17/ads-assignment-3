# Algorithms and Data Structures
## Assignment 3: Array-Based Sequences, Dynamic Resizing & Insertion Sort

## Objectives
1. Observe geometric ($\times 2$) vs. arithmetic ($+c$) dynamic array resizing, shifting costs, and Insertion Sort input sensitivity by running `benchmark.py`, then **mathematically predict** how copy and shift counts scale when inputs double (`experiment.md`).
2. Avoid mutable 2D aliasing traps (`make_grid`) and implement the core `DynamicArray` class backed by `ctypes.py_object`.
3. Extend `DynamicArray` with negative indexing, `insert(k, value)`, and `pop()` with hysteresis shrinking ($< \frac{1}{4}$ capacity).
4. Implement a **stable, in-place Insertion Sort** (`sort_records_insertion`) that runs in $O(n)$ on nearly-sorted data.
5. Maintain clean **incremental Git commits** (at least 5 new commits, one per milestone).

---

## AI-Responsible Learning Policy
You **ARE allowed** to use AI tools (ChatGPT, Claude, Gemini, GitHub Copilot, etc.) as a **study partner** to explain concepts, trace pointer/index shifts, or help debug your code — on **two strict conditions**:
1. **Understand every line you submit.** Treat AI as a tutor, not a copy-paste machine. Your actual mastery will be verified in class via a **5-minute closed-book Micro-Quiz** (and/or brief oral spot-checks) directly based on these exact problems.
2. **Do NOT tamper** with `tests/grade.py`, `benchmark.py`, or `.github/workflows/autograde.yml` (monitored via integrity hash), and do not copy solutions verbatim from classmates.

---

## Grading Rubric (10 Points)

| Milestone | File | Task | Points |
| :--- | :--- | :--- | :---: |
| Commit 1 | `student.json` | Update with your Student ID and Full Name | 1 |
| Commit 2 | `experiment.md` | Run `python benchmark.py`, record Part 1 observations (1 pt) & derive Part 2 scaling predictions (1 pt) | 2 |
| Commit 3 | `algorithms.py` | Implement `make_grid()` and `DynamicArray` core (`__getitem__`, `append`, `_resize`) *(1 pt core + 1 pt ctypes/speed)* | 2 |
| Commit 4 | `algorithms.py` | Extend `DynamicArray` with negative indexing, `insert(k, value)`, and `pop()` with `< cap // 4` shrinking *(1 pt correctness + 1 pt shrink/speed)* | 2 |
| Commit 5 | `algorithms.py` | Implement `sort_records_insertion()` (stable, in-place) *(1 pt stability/correctness + 1 pt $O(n)$ nearly-sorted)* | 2 |
| Git Audit | Git history | At least 5 incremental commits covering all milestones (total $\ge 6$ commits) | 1 |

---

## Task Specifications

### Task 1: Student Info (`student.json`) — 1 Point
Replace the placeholder values with your real Student ID and Full Name:
```json
{
  "student_id": "6601012610001",
  "full_name": "Somchai Jaidee"
}
```
> **Important:** Do this step **first**, because `benchmark.py` generates personalized experiment sizes from your `student_id`.

---

### Task 2: Observe & Predict Benchmark (`benchmark.py` $\to$ `experiment.md`) — 2 Points
After updating `student.json`, run:
```bash
python benchmark.py
```
This runs three live experiments tailored to your Student ID:
- **Experiment A:** Geometric doubling ($\times 2$) vs. Arithmetic growth ($+c$) copy counts
- **Experiment B:** Insertion Sort comparisons & shifts on Best (sorted) vs. Worst (reverse-sorted) inputs
- **Experiment C:** Element shifting in `insert(k, val)`, plus timing/RAM observations for `append()` vs. `insert(0)`, `s = s + c` vs. `''.join()`, and `list` vs. `array('i')`

Open `experiment.md` and complete:
- **Part 1 — Observe (1 pt):** Record the 5 exact measured integers from your terminal output.
- **Part 2 — Predict (1 pt):** Mathematically derive the 4 exact integers when input sizes double (`2 * n_geo`, `2 * n_arith`, `2 * n_sort`) using the summation & doubling laws from lecture.

---

### Task 3 (Problem 1): `make_grid` & `DynamicArray` Core — 2 Points
**File:** `algorithms.py` | **Target:** $O(\text{rows} \cdot \text{cols})$ & $O(1)^*$ amortized `append`

1. **`make_grid(rows, cols, fill=0)`:** Return a `rows × cols` 2D list where every row is an **independent** list object (avoiding the `[[fill] * cols] * rows` aliasing trap).
2. **`DynamicArray` Core:** The low-level `ctypes` boilerplate (`__init__`, `__len__`, `_make_array`) is provided. Implement:
   - `__getitem__(self, k)` — validate bounds (`0 <= k < self._n`), raise `IndexError` if invalid, and return `self._A[k]`.
   - `append(self, obj)` — double capacity via `_resize(2 * self._capacity)` when full, store `obj`, and increment `self._n`.
   - `_resize(self, c)` — allocate new `ctypes` array `B`, copy all `self._n` elements, and update `self._A` and `self._capacity`.

- **Core (1 pt):** `make_grid` (zero row aliasing) + `DynamicArray` core correctness.
- **Low-Level & Speed (1 pt):** 50,000 appends in $< 0.8\text{ s}$ with genuine `ctypes.Array` doubling (`1 -> 2 -> 4 -> ... -> 65536`). Do **not** use Python `list` inside `DynamicArray`.

---

### Task 4 (Problem 2): Extending `DynamicArray` — 2 Points
**File:** `algorithms.py` | **Target:** $O(n - k + 1)^*$ `insert`, $O(1)^*$ amortized `pop`

Extend `DynamicArray` with three enhancements:
1. **Negative Indexing in `__getitem__(self, k)`:** Support `-self._n <= k < 0` (e.g., `arr[-1]` returns the last element; out-of-range raises `IndexError`).
2. **`insert(self, k, value)`:** Validate `0 <= k <= self._n` (else raise `IndexError`), double capacity if full, shift `self._A[k .. self._n - 1]` right by 1, store `value` at `self._A[k]`, and increment `self._n`.
3. **`pop(self)` with Hysteresis Shrinking:**
   - If empty, raise `IndexError`.
   - Save `self._A[self._n - 1]`, clear that slot to `None` (help garbage collection), and decrement `self._n`.
   - **Shrink rule:** If `0 < self._n < self._capacity // 4` and `self._capacity > 1`, call `self._resize(self._capacity // 2)`.

- **Correctness (1 pt):** Negative indices, `insert` at front/middle/end, `pop` + empty `IndexError`, randomized cross-check vs. Python `list`.
- **Shrinking & Speed (1 pt):** Verifies exact shrink threshold (`n = 512` at cap `2048` does **not** shrink; `n = 511` **shrinks** to `1024`) and 20,000 appends + 20,000 pops finish in $< 0.8\text{ s}$.

---

### Task 5 (Problem 3): `sort_records_insertion(records, key_index=0)` — 2 Points
**File:** `algorithms.py` | **Target:** $O(n)$ best/nearly-sorted, $O(n^2)$ worst, $O(1)$ space

Sort a list of tuples `records` **in-place** in nondecreasing order of `record[key_index]` using **Stable Insertion Sort**:
- Must mutate `records` in-place and return `None`.
- Must be **stable**: records with equal `record[key_index]` keep their original relative order (shift only while `records[j - 1][key_index] > cur_key`, **not** `>=`).
- Do **not** use `.sort()` or `sorted()`.
- **Stability & Correctness (1 pt):** Edge cases, duplicate keys with distinct labels, custom `key_index`, randomized tests.
- **$O(n)$ Nearly-Sorted Speed (1 pt):** 40,000 nearly-sorted records finish in $< 0.6\text{ s}$ (true Insertion Sort finishes in ~10 ms; non-adaptive $O(n^2)$ sorts time out).

---

## Step-by-Step Git Workflow

1. **Fork** this repository to your own GitHub account and enable **GitHub Actions** in the Actions tab.
2. **Clone** your fork:
   ```bash
   git clone https://github.com/<your-username>/ads-assignment-3.git
   cd ads-assignment-3
   ```
3. **Milestone 1 (1 pt):** Update `student.json`, then commit:
   ```bash
   git add student.json
   git commit -m "chore: add student info"
   ```
4. **Milestone 2 (2 pts):** Run `python benchmark.py`, fill in `experiment.md`, then commit:
   ```bash
   git add experiment.md
   git commit -m "docs: record array benchmark observations and scaling predictions"
   ```
5. **Milestone 3 (2 pts):** Implement `make_grid()` and `DynamicArray` core (`__getitem__`, `append`, `_resize`) in `algorithms.py`, then commit:
   ```bash
   git add algorithms.py
   git commit -m "feat: implement make_grid and DynamicArray core"
   ```
6. **Milestone 4 (2 pts):** Add negative indexing, `insert()`, and `pop()` with shrinking in `algorithms.py`, then commit:
   ```bash
   git add algorithms.py
   git commit -m "feat: add negative indexing, insert, and pop with shrinking"
   ```
7. **Milestone 5 (2 pts):** Implement `sort_records_insertion()` in `algorithms.py`, then commit:
   ```bash
   git add algorithms.py
   git commit -m "feat: implement stable in-place sort_records_insertion"
   ```
8. **Push & Verify:**
   ```bash
   git push origin main
   ```
   Check the **Actions** tab on GitHub for your **Scorecard** and green checkmark (✓).

---

## Local Testing
Run the autograder locally before pushing:
```bash
python tests/grade.py
cat summary.md
```
