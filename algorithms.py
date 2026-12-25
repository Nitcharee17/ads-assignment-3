from __future__ import annotations

import ctypes
from typing import Any


# ==============================================================================
# COMMIT 3 (Problem 1): 2D Grid Without Aliasing & DynamicArray Core
# ==============================================================================


def make_grid(rows: int, cols: int, fill: Any = 0) -> list[list[Any]]:
    """Create a rows x cols 2D list filled with `fill` WITHOUT row aliasing.

    Context (Mutable Aliasing Trap):
      Writing `[[fill] * cols] * rows` creates `rows` references to the SAME
      inner list object, so mutating `grid[0][1]` mutates every row!

    Requirements:
      - Return a list of `rows` independent lists, each of length `cols`
        initialized with `fill`.
      - Mutating `grid[r][c]` must NEVER affect any other row `grid[r2][c]`.
      - Handle `rows == 0` (returns `[]`) and `cols == 0` (returns `[[] for _ in range(rows)]`).

    Target Time Complexity: O(rows * cols)
    """
    # TODO (Commit 3): Build rows independent inner lists
    if rows == 0:
        return []
    return [[fill for _ in range(cols)] for _ in range(rows)]


class DynamicArray:
    """A dynamic array class akin to a simplified Python list.

    The low-level ctypes boilerplate (`__init__`, `__len__`, `_make_array`) is
    provided for you. Do NOT replace `self._A` with a Python `list`.

    - Commit 3 (Problem 1):
        Implement `__getitem__`, `append`, and `_resize`.
    - Commit 4 (Problem 2):
        1. Extend `__getitem__` to support negative indices (e.g., `arr[-1]`).
        2. Implement `insert(k, value)` with right-shifting & dynamic growth.
        3. Implement `pop()` with vacated-slot cleanup (`None`) and shrinking
           when `0 < self._n < self._capacity // 4`.
    """

    def __init__(self) -> None:
        """Create an empty array with initial capacity 1 (provided)."""
        self._n: int = 0
        self._capacity: int = 1
        self._A = self._make_array(self._capacity)

    def __len__(self) -> int:
        """Return number of elements stored in the array (provided)."""
        return self._n

    def _make_array(self, c: int) -> Any:
        """Return new raw ctypes array with capacity c (provided)."""
        return (c * ctypes.py_object)()

    # --- Commit 3 (Core) + Commit 4 (Negative Indexing) ---

    def __getitem__(self, k: int) -> Any:
        if k < 0:
            k += self._n
        if not 0 <= k < self._n:
            raise IndexError("invalid index")
        return self._A[k]

    def _resize(self, c: int) -> None:
        B = self._make_array(c)
        for k in range(self._n):
            B[k] = self._A[k]
        self._A = B
        self._capacity = c

    def append(self, obj: Any) -> None:
        if self._n == self._capacity:
            self._resize(2 * self._capacity)
        self._A[self._n] = obj
        self._n += 1

    def insert(self, k: int, value: Any) -> None:
        if k < 0:
            k += self._n
        if not 0 <= k <= self._n:
            raise IndexError("invalid index")
        if self._n == self._capacity:
            self._resize(2 * self._capacity)
        for j in range(self._n, k, -1):
            self._A[j] = self._A[j - 1]
        self._A[k] = value
        self._n += 1

    def pop(self, k: int = -1) -> Any:
        if self._n == 0:
            raise IndexError("pop from empty array")
        if k < 0:
            k += self._n
        if not 0 <= k < self._n:
            raise IndexError("invalid index")
        value = self._A[k]
        for j in range(k, self._n - 1):
            self._A[j] = self._A[j + 1]
        self._A[self._n - 1] = None
        self._n -= 1
        if self._capacity > 1 and self._n < self._capacity // 4:
            self._resize(max(1, self._capacity // 2))
        return value


# ==============================================================================
# COMMIT 5 (Problem 3): Stable In-Place Insertion Sort
# ==============================================================================


def sort_records_insertion(records: list[tuple[Any, ...]], key_index: int = 0) -> None:
    for i in range(1, len(records)):
        current = records[i]
        cur_key = current[key_index]
        j = i - 1
        while j >= 0 and records[j][key_index] > cur_key:
            records[j + 1] = records[j]
            j -= 1
        records[j + 1] = current
