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
    if rows <= 0:
        return []
    if cols <= 0:
        return [[] for _ in range(rows)]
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
            raise IndexError("index out of range")
        return self._A[k]

    def append(self, obj: Any) -> None:
      if self._n == self._capacity:
          self._resize(2 * self._capacity if self._capacity > 0 else 1)
      self._A[self._n] = obj
      self._n += 1

    def _resize(self, new_cap: int) -> None:
        B = self._make_array(new_cap)
        for k in range(self._n):
            B[k] = self._A[k]
        self._A = B
        self._capacity = new_cap

   # --- Commit 4 (Problem 2: insert & pop with shrinking) ---

    def insert(self, k: int, value: Any) -> None:
      if not 0 <= k <= self._n:
          raise IndexError("invalid index")
      if self._n == self._capacity:
          self._resize(2 * self._capacity if self._capacity > 0 else 1)
      for j in range(self._n, k, -1):
          self._A[j] = self._A[j - 1]
      self._A[k] = value
      self._n += 1

    def pop(self) -> Any:
      if self._n == 0:
          raise IndexError("pop from empty array")
      value = self._A[self._n - 1]
      self._A[self._n - 1] = None
      self._n -= 1
      if 0 < self._n < self._capacity // 4:
          new_cap = max(1, self._capacity // 2)
          self._resize(new_cap)
      return value


# ==============================================================================
# COMMIT 5 (Problem 3): Stable In-Place Insertion Sort
# ==============================================================================


def sort_records_insertion(records: list[tuple[Any, ...]], key_index: int = 0) -> None:
    """Sort `records` IN-PLACE in nondecreasing order of `record[key_index]`
    using STABLE Insertion Sort.

    Requirements:
      - Mutate `records` in-place (return None).
      - Must be STABLE: if two records have equal `record[key_index]`, their
        original relative order MUST be preserved!
        (Hint: shift while `records[j - 1][key_index] > cur_key`, NOT `>=`.)
      - Do NOT use Python's built-in `.sort()` or `sorted()`.
      - Must run in O(n) time on already-sorted or nearly-sorted inputs.

    Examples:
      data = [(85, "Ann"), (70, "Bob"), (85, "Cat"), (70, "Dan")]
      sort_records_insertion(data, key_index=0)
      # data is now: [(70, "Bob"), (70, "Dan"), (85, "Ann"), (85, "Cat")]

    Target Time Complexity: O(n) best/nearly-sorted | O(n^2) worst | O(1) space
    """
    # TODO (Commit 5): Implement stable in-place Insertion Sort
    for i in range(1, len(records)):
        current = records[i]
        key = current[key_index]
        j = i - 1
        while j >= 0 and records[j][key_index] > key:
            records[j + 1] = records[j]
            j -= 1
        records[j + 1] = current
   
