# Array-Based Sequences Benchmark: Observe & Predict

> **Instructions (Commit 2):**
> 1. Update `student.json` first.
> 2. Run `python benchmark.py` in your terminal.
> 3. Replace every `TODO` in **Part 1** with your exact measured values from the terminal.
> 4. Replace every `TODO` in **Part 2** with your **exact mathematical predictions** for the doubled input sizes (these are NOT run by `benchmark.py` — derive them using the summation & doubling formulas from Week 2.5 and Week 3!).

---

## Part 1: Observed Values (from `python benchmark.py`) — 1 Point

<!-- Do NOT rename the keys on the left of '='; replace TODO with exact integers -->
- `geo_total_copies` = TODO
- `arith_total_copies` = TODO
- `insertion_best_comps` = TODO
- `insertion_worst_shifts` = TODO
- `insert_k_shifts` = TODO

---

## Part 2: Scaling Predictions (Derive Mathematically) — 1 Point

Using your personalized `n_geo`, `c`, `m`, `n_sort`, and `k_shift` printed by `python benchmark.py`, predict the exact integer values below:

1. **`predict_geo_copies_2n`**: Total copy operations for geometric doubling ($\times 2$, starting from capacity `1`) when appending `2 * n_geo` elements *(Hint: $1 + 2 + 4 + \dots + N/2 = N - 1$ for power-of-two $N$)*
2. **`predict_arith_copies_2n`**: Total copy operations for arithmetic growth (`+c`, starting from capacity `c`) when appending `2 * n_arith = (2m) * c` elements *(Hint: $c \cdot \sum_{i=1}^{2m-1} i = c \cdot \frac{(2m)(2m - 1)}{2}$)*
3. **`predict_insertion_worst_shifts_2n`**: Total shifts of Insertion Sort in the worst case (reverse sorted) when input size doubles to `2 * n_sort` *(Hint: $\sum_{k=1}^{N-1} k = \frac{N(N-1)}{2}$)*
4. **`predict_insert_k_shifts_2n`**: Exact elements shifted right when calling `insert(k_shift, val)` on a list of length `2 * n_sort` *(Hint: $N - k$)*

<!-- Do NOT rename the keys on the left of '='; replace TODO with exact integers -->
- `predict_geo_copies_2n` = TODO
- `predict_arith_copies_2n` = TODO
- `predict_insertion_worst_shifts_2n` = TODO
- `predict_insert_k_shifts_2n` = TODO
