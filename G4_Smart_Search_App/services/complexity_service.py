"""Pure theory calculations and beginner-friendly lessons for Complexity Lab."""

import math
from collections.abc import Sequence

import pandas as pd


LESSONS = [
    {
        "title": "What is Binary Search?",
        "text": "Binary Search checks the middle of a sorted list, then keeps only the half that can contain the target.",
        "example": "In [10, 20, 30, 40, 50], searching for 50 starts at 30 and continues only to the right.",
    },
    {
        "title": "What is Linear Search?",
        "text": "Linear Search checks items one at a time from the beginning until it finds the target or reaches the end.",
        "example": "In [10, 20, 30, 40], searching for 40 checks 10, 20, 30, then 40.",
    },
    {
        "title": "Divide and Conquer",
        "text": "A divide-and-conquer algorithm splits a problem into smaller pieces, solves the relevant piece, and combines or returns the result.",
        "example": "Binary Search halves the remaining sorted range after each comparison.",
    },
    {
        "title": "Best, Average, and Worst Case",
        "text": "Best case is the least work for an input, average case is typical work, and worst case is the greatest work.",
        "example": "Binary Search is best-case O(1) when the first middle item matches, and worst-case O(log n).",
    },
    {
        "title": "Auxiliary Space",
        "text": "Auxiliary space is extra memory an algorithm uses while it runs, not the memory holding the input list.",
        "example": "This project's iterative Binary Search stores only low, high, middle, and a few counters, so it uses O(1) auxiliary space.",
    },
    {
        "title": "Master Theorem",
        "text": "The Master Theorem estimates the growth of recurrences shaped like T(n) = a*T(n/b) + Theta(n^d).",
        "example": "Compare d with log_b(a) to decide which case describes the recurrence.",
    },
    {
        "title": "Binary Search Recurrence",
        "text": "Each Binary Search step reduces the remaining input by about half and performs constant comparison work.",
        "example": "T(n) = T(n/2) + Theta(1), so a=1, b=2, d=0 and log_2(1)=0. Case 2 gives Theta(log n).",
    },
    {
        "title": "Why the List Must Be Sorted",
        "text": "The middle comparison only tells us which half to discard when the list is ordered by the same key used for searching.",
        "example": "If [10, 30, 20, 40] is treated as sorted, comparing 20 with 30 cannot safely rule out either side.",
    },
]


def _format_power(exponent: float) -> str:
    """Format n^0 and n^1 in their simpler beginner-friendly forms."""
    if math.isclose(exponent, 0.0, abs_tol=1e-9):
        return "1"
    if math.isclose(exponent, 1.0, abs_tol=1e-9):
        return "n"
    return f"n^{exponent:g}"


def master_theorem_case(a: float, b: float, d: float) -> dict[str, object]:
    """Classify T(n)=a*T(n/b)+Theta(n^d) and explain the result step by step."""
    values = (a, b, d)
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in values):
        raise ValueError("a, b, and d must be numeric values.")
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("a, b, and d must be finite numbers.")
    if a < 1:
        raise ValueError("a must be at least 1.")
    if b <= 1:
        raise ValueError("b must be greater than 1.")
    if d < 0:
        raise ValueError("d must be non-negative.")

    critical_exponent = math.log(float(a), float(b))
    tolerance = 1e-9 * max(1.0, abs(critical_exponent), abs(float(d)))
    steps = [
        f"Start with T(n) = {a}*T(n/{b}) + Theta(n^{d}).",
        f"Compare d={d} with log_{b}({a})={critical_exponent:.6g}.",
    ]

    if float(d) < critical_exponent - tolerance:
        case = 1
        theta_result = f"Theta({_format_power(critical_exponent)})"
        steps.append("Case 1: f(n) grows more slowly, so the recursive work dominates.")
    elif math.isclose(float(d), critical_exponent, rel_tol=1e-9, abs_tol=tolerance):
        case = 2
        power = _format_power(float(d))
        theta_result = "Theta(log n)" if power == "1" else f"Theta({power} log n)"
        steps.append("Case 2: f(n) matches the critical power, so multiply it by log n.")
    else:
        case = 3
        theta_result = f"Theta({_format_power(float(d))})"
        steps.append("Case 3: f(n) grows faster than the recursive work.")
        steps.append(
            "The regularity condition holds for polynomial f(n): a/b^d is less than 1."
        )

    steps.append(f"Therefore the solution is {theta_result}.")
    return {
        "case": case,
        "critical_exponent": critical_exponent,
        "theta_result": theta_result,
        "steps": steps,
    }


def binary_search_master_steps() -> list[dict[str, object]]:
    """Derive the Binary Search recurrence walkthrough from the calculator."""
    result = master_theorem_case(1, 2, 0)
    steps: list[dict[str, object]] = [
        {
            "title": "Write the recurrence",
            "formula": r"T(n) = T(n/2) + \Theta(1)",
            "text": "There is one smaller subproblem, half the size, and each call does constant work.",
        },
        {
            "title": "Identify a, b, and d",
            "formula": r"a=1,\quad b=2,\quad f(n)=\Theta(n^0),\quad d=0",
            "text": "The non-recursive work Theta(1) is Theta(n^0).",
        },
        {
            "title": "Find the critical exponent",
            "formula": r"n^{\log_2(1)} = n^0 = 1",
            "text": f"The calculator gives log_2(1)={result['critical_exponent']:.0f}.",
        },
        {
            "title": "Compare the two growth rates",
            "formula": r"f(n)=\Theta(1)\text{ matches }n^{\log_2(1)}=1",
            "text": "The polynomial work and critical recursive work have the same order, so this is Case 2.",
        },
        {
            "title": "State the result",
            "formula": r"\Theta(n^0\log n)=\Theta(\log n)",
            "text": str(result["theta_result"]),
        },
    ]
    steps.extend(
        {"title": f"Calculator step {index + 1}", "formula": "", "text": text}
        for index, text in enumerate(result["steps"])
    )
    return steps


def recursion_tree_levels(n: int) -> list[dict[str, int]]:
    """Return Binary Search problem sizes, unit work, and total level counts."""
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError("n must be a positive whole number.")

    problem_sizes: list[int] = []
    current_size = n
    while True:
        problem_sizes.append(current_size)
        if current_size == 1:
            break
        current_size //= 2

    total_levels = len(problem_sizes)
    total_work = total_levels
    return [
        {
            "level": level,
            "problem_size": size,
            "work_at_level": 1,
            "total_levels": total_levels,
            "total_work": total_work,
        }
        for level, size in enumerate(problem_sizes)
    ]


def complexity_table() -> pd.DataFrame:
    """Return time, auxiliary-space, and sorted-input facts for both searches."""
    return pd.DataFrame(
        [
            {
                "algorithm": "Linear Search",
                "best_time": "O(1)",
                "average_time": "O(n)",
                "worst_time": "O(n)",
                "auxiliary_space": "O(1)",
                "requirement": "Any order",
                "note": "Checks items one by one.",
            },
            {
                "algorithm": "Binary Search (iterative)",
                "best_time": "O(1)",
                "average_time": "O(log n)",
                "worst_time": "O(log n)",
                "auxiliary_space": "O(1)",
                "requirement": "Requires sorted data using the search key",
                "note": "Recursive Binary Search uses O(log n) call-stack space.",
            },
        ],
        columns=(
            "algorithm",
            "best_time",
            "average_time",
            "worst_time",
            "auxiliary_space",
            "requirement",
            "note",
        ),
    )


def growth_table(sizes: Sequence[int]) -> pd.DataFrame:
    """Return worst-case comparison counts for Linear and Binary Search."""
    rows: list[dict[str, int]] = []
    for size in sizes:
        if isinstance(size, bool) or not isinstance(size, int) or size < 1:
            raise ValueError("Every input size must be a positive whole number.")
        rows.append(
            {
                "n": size,
                "linear_worst_case_comparisons": size,
                "binary_worst_case_comparisons": size.bit_length(),
            }
        )
    return pd.DataFrame.from_records(
        rows,
        columns=("n", "linear_worst_case_comparisons", "binary_worst_case_comparisons"),
    ).astype("int64")