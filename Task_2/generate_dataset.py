#!/usr/bin/env python3
"""Deterministic synthetic dataset generator for FossLang -> Python 3 translation.

Generates:
  - Task_2/data/train.json  (400 paired examples across 5 categories)
  - Task_2/data/test.json   (30 held-out programs with unit tests)

FossLang grammar covered:
  - Variables & arithmetic: `set x := expr;` with `+`, `-`, `*`, `/`, `%`
  - 1-based lists & length: `list a := [10, 20, 30];`, `a@1` -> `a[0]`, `a@i` -> `a[i - 1]`, `len(a)`
  - Conditionals: `when (cond) do ... otherwise ... end` (and optional `otherwise`)
  - Inclusive counter loops: `loop i from a to b do ... end` -> `for i in range(a, b + 1):`
  - Functions: `fn name(p1, p2) -> ... give expr; end` -> `def name(p1, p2): ... return expr`
"""

from __future__ import annotations

import ast
import json
import random
from pathlib import Path
from typing import Any, Callable


SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR / "data"
SEED = 42
TARGET_TRAIN_COUNT = 400


def _exec_and_verify(fn_name: str, python_code: str, tests: list[dict[str, Any]]) -> None:
    """Validate syntax with ast.parse and verify every test case against the reference code."""
    ast.parse(python_code)
    namespace: dict[str, Any] = {}
    exec(python_code, namespace)
    fn = namespace.get(fn_name)
    if not callable(fn):
        raise ValueError(f"Function '{fn_name}' not defined in generated code:\n{python_code}")
    for idx, case in enumerate(tests):
        actual = fn(*case["args"])
        expected = case["expected"]
        if actual != expected:
            raise AssertionError(
                f"{fn_name} test #{idx} failed for args={case['args']}: "
                f"expected={expected!r}, actual={actual!r}"
            )


def _build_entry(
    entry_id: str,
    category: str,
    fn_name: str,
    fosslang: str,
    python_code: str,
    test_args_list: list[list[Any]],
) -> dict[str, Any]:
    """Build a dataset entry by executing reference Python to compute verified expected outputs."""
    ast.parse(python_code)
    namespace: dict[str, Any] = {}
    exec(python_code, namespace)
    fn = namespace[fn_name]
    tests = []
    for args in test_args_list:
        expected = fn(*args)
        # Verify JSON serializability
        json.dumps(args)
        json.dumps(expected)
        tests.append({"args": args, "expected": expected})
    _exec_and_verify(fn_name, python_code, tests)
    return {
        "id": entry_id,
        "category": category,
        "fn_name": fn_name,
        "fosslang": fosslang.strip(),
        "python": python_code.strip(),
        "tests": tests,
    }


def _gen_arithmetic(rng: random.Random, idx: int) -> tuple[str, str, str, list[list[Any]]]:
    variant = idx % 7
    p1 = rng.choice(["a", "x", "p", "u", "n"])
    p2 = rng.choice(["b", "y", "q", "v", "m"])
    while p2 == p1:
        p2 = rng.choice(["b", "y", "q", "v", "m"])
    v1 = rng.choice(["tmp", "res", "val", "acc", "mid"])
    v2 = rng.choice(["out", "tot", "ans", "fin"])
    c1 = rng.randint(2, 12)
    c2 = rng.randint(1, 9)
    c3 = rng.randint(2, 7)

    if variant == 0:
        fn = f"arith_lin_{idx}"
        fl = (
            f"fn {fn}({p1}, {p2}) ->\n"
            f"    set {v1} := {p1} * {c1} + {p2};\n"
            f"    set {v2} := {v1} - {c2};\n"
            f"    give {v2};\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}, {p2}):\n"
            f"    {v1} = {p1} * {c1} + {p2}\n"
            f"    {v2} = {v1} - {c2}\n"
            f"    return {v2}"
        )
        args = [[rng.randint(-10, 20), rng.randint(-10, 20)] for _ in range(3)]
    elif variant == 1:
        fn = f"arith_mod_{idx}"
        fl = (
            f"fn {fn}({p1}, {p2}) ->\n"
            f"    set {v1} := {p1} + {p2} * {c1};\n"
            f"    set {v2} := {v1} % {c3};\n"
            f"    give {v2};\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}, {p2}):\n"
            f"    {v1} = {p1} + {p2} * {c1}\n"
            f"    {v2} = {v1} % {c3}\n"
            f"    return {v2}"
        )
        args = [[rng.randint(0, 40), rng.randint(0, 30)] for _ in range(3)]
    elif variant == 2:
        fn = f"arith_div_{idx}"
        d = rng.choice([2, 4, 5, 10])
        fl = (
            f"fn {fn}({p1}, {p2}) ->\n"
            f"    set {v1} := ({p1} + {p2}) * {d};\n"
            f"    set {v2} := {v1} / {d};\n"
            f"    give {v2} + {c2};\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}, {p2}):\n"
            f"    {v1} = ({p1} + {p2}) * {d}\n"
            f"    {v2} = {v1} / {d}\n"
            f"    return {v2} + {c2}"
        )
        args = [[rng.randint(1, 25), rng.randint(1, 25)] for _ in range(3)]
    elif variant == 3:
        fn = f"arith_avg_{idx}"
        fl = (
            f"fn {fn}({p1}, {p2}) ->\n"
            f"    set {v1} := {p1} * {c2};\n"
            f"    set {v2} := {p2} * {c2};\n"
            f"    give ({v1} + {v2}) / 2;\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}, {p2}):\n"
            f"    {v1} = {p1} * {c2}\n"
            f"    {v2} = {p2} * {c2}\n"
            f"    return ({v1} + {v2}) / 2"
        )
        args = [[2 * rng.randint(1, 15), 2 * rng.randint(1, 15)] for _ in range(3)]
    elif variant == 4:
        fn = f"arith_poly_{idx}"
        fl = (
            f"fn {fn}({p1}) ->\n"
            f"    set {v1} := {p1} * {p1};\n"
            f"    set {v2} := {v1} + {c1} * {p1} - {c2};\n"
            f"    give {v2};\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}):\n"
            f"    {v1} = {p1} * {p1}\n"
            f"    {v2} = {v1} + {c1} * {p1} - {c2}\n"
            f"    return {v2}"
        )
        args = [[rng.randint(-8, 12)] for _ in range(3)]
    elif variant == 5:
        fn = f"arith_rem_{idx}"
        fl = (
            f"fn {fn}({p1}, {p2}) ->\n"
            f"    set {v1} := ({p1} * {c1}) % {c3};\n"
            f"    set {v2} := ({p2} + {c2}) * {v1};\n"
            f"    give {v2} - {p1};\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}, {p2}):\n"
            f"    {v1} = ({p1} * {c1}) % {c3}\n"
            f"    {v2} = ({p2} + {c2}) * {v1}\n"
            f"    return {v2} - {p1}"
        )
        args = [[rng.randint(1, 20), rng.randint(1, 20)] for _ in range(3)]
    else:
        fn = f"arith_triple_{idx}"
        fl = (
            f"fn {fn}({p1}, {p2}, k) ->\n"
            f"    set {v1} := {p1} * k - {p2};\n"
            f"    set {v2} := ({v1} + {c1}) % {c3};\n"
            f"    give {v1} + {v2};\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}, {p2}, k):\n"
            f"    {v1} = {p1} * k - {p2}\n"
            f"    {v2} = ({v1} + {c1}) % {c3}\n"
            f"    return {v1} + {v2}"
        )
        args = [[rng.randint(1, 15), rng.randint(0, 10), rng.randint(1, 6)] for _ in range(3)]

    return fn, fl, py, args


def _gen_lists(rng: random.Random, idx: int) -> tuple[str, str, str, list[list[Any]]]:
    variant = idx % 7
    lst = rng.choice(["nums", "arr", "xs", "vals", "items"])
    c_vals = [rng.randint(1, 30) for _ in range(rng.randint(3, 5))]
    c_str = ", ".join(str(v) for v in c_vals)
    pos1 = rng.randint(1, len(c_vals))
    pos2 = rng.randint(1, len(c_vals))
    k = rng.randint(2, 6)

    if variant == 0:
        fn = f"list_lit_idx_{idx}"
        fl = (
            f"fn {fn}(offset) ->\n"
            f"    list {lst} := [{c_str}];\n"
            f"    set r := {lst}@{pos1} + {lst}@{pos2} + offset;\n"
            f"    give r;\n"
            f"end"
        )
        py = (
            f"def {fn}(offset):\n"
            f"    {lst} = [{c_str}]\n"
            f"    r = {lst}[{pos1 - 1}] + {lst}[{pos2 - 1}] + offset\n"
            f"    return r"
        )
        args = [[rng.randint(-5, 15)] for _ in range(3)]
    elif variant == 1:
        fn = f"list_lit_len_{idx}"
        fl = (
            f"fn {fn}(scale) ->\n"
            f"    list {lst} := [{c_str}];\n"
            f"    set n := len({lst});\n"
            f"    give ({lst}@1 + {lst}@n) * scale;\n"
            f"end"
        )
        py = (
            f"def {fn}(scale):\n"
            f"    {lst} = [{c_str}]\n"
            f"    n = len({lst})\n"
            f"    return ({lst}[0] + {lst}[n - 1]) * scale"
        )
        args = [[rng.randint(1, 7)] for _ in range(3)]
    elif variant == 2:
        fn = f"list_param_ends_{idx}"
        fl = (
            f"fn {fn}({lst}) ->\n"
            f"    set n := len({lst});\n"
            f"    give {lst}@1 + {lst}@n;\n"
            f"end"
        )
        py = (
            f"def {fn}({lst}):\n"
            f"    n = len({lst})\n"
            f"    return {lst}[0] + {lst}[n - 1]"
        )
        args = [[[rng.randint(-10, 30) for _ in range(rng.randint(2, 6))]] for _ in range(3)]
    elif variant == 3:
        fn = f"list_param_at_{idx}"
        fl = (
            f"fn {fn}({lst}, pos) ->\n"
            f"    set val := {lst}@pos;\n"
            f"    give val * {k} - len({lst});\n"
            f"end"
        )
        py = (
            f"def {fn}({lst}, pos):\n"
            f"    val = {lst}[pos - 1]\n"
            f"    return val * {k} - len({lst})"
        )
        args = []
        for _ in range(3):
            arr = [rng.randint(1, 25) for _ in range(rng.randint(3, 6))]
            args.append([arr, rng.randint(1, len(arr))])
    elif variant == 4:
        fn = f"list_pair_diff_{idx}"
        fl = (
            f"fn {fn}({lst}) ->\n"
            f"    set first := {lst}@1;\n"
            f"    set second := {lst}@2;\n"
            f"    give second * {k} - first;\n"
            f"end"
        )
        py = (
            f"def {fn}({lst}):\n"
            f"    first = {lst}[0]\n"
            f"    second = {lst}[1]\n"
            f"    return second * {k} - first"
        )
        args = [[[rng.randint(0, 30) for _ in range(rng.randint(2, 5))]] for _ in range(3)]
    elif variant == 5:
        fn = f"list_safe_pick_{idx}"
        p = rng.choice([2, 3, 4])
        fl = (
            f"fn {fn}({lst}) ->\n"
            f"    when (len({lst}) >= {p}) do\n"
            f"        give {lst}@{p};\n"
            f"    otherwise\n"
            f"        give {lst}@1;\n"
            f"    end\n"
            f"end"
        )
        py = (
            f"def {fn}({lst}):\n"
            f"    if len({lst}) >= {p}:\n"
            f"        return {lst}[{p - 1}]\n"
            f"    else:\n"
            f"        return {lst}[0]"
        )
        args = [
            [[rng.randint(1, 20) for _ in range(p - 1)]],
            [[rng.randint(1, 20) for _ in range(p)]],
            [[rng.randint(1, 20) for _ in range(p + 2)]],
        ]
    else:
        fn = f"list_weighted_two_{idx}"
        fl = (
            f"fn {fn}({lst}) ->\n"
            f"    list w := [{k}, {k + 1}, {k + 2}];\n"
            f"    give {lst}@1 * w@1 + {lst}@2 * w@2 + {lst}@3 * w@3;\n"
            f"end"
        )
        py = (
            f"def {fn}({lst}):\n"
            f"    w = [{k}, {k + 1}, {k + 2}]\n"
            f"    return {lst}[0] * w[0] + {lst}[1] * w[1] + {lst}[2] * w[2]"
        )
        args = [[[rng.randint(1, 12) for _ in range(3)]] for _ in range(3)]

    return fn, fl, py, args


def _gen_conditionals(rng: random.Random, idx: int) -> tuple[str, str, str, list[list[Any]]]:
    variant = idx % 7
    p1 = rng.choice(["x", "a", "val", "score", "n"])
    p2 = rng.choice(["y", "b", "lim", "base", "m"])
    while p2 == p1:
        p2 = rng.choice(["y", "b", "lim", "base", "m"])
    c1 = rng.randint(1, 25)
    c2 = rng.randint(2, 10)
    c3 = rng.randint(1, 15)

    if variant == 0:
        fn = f"cond_thresh_{idx}"
        op = rng.choice([">", ">=", "<", "<="])
        fl = (
            f"fn {fn}({p1}) ->\n"
            f"    when ({p1} {op} {c1}) do\n"
            f"        give {p1} + {c2};\n"
            f"    otherwise\n"
            f"        give {p1} - {c3};\n"
            f"    end\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}):\n"
            f"    if {p1} {op} {c1}:\n"
            f"        return {p1} + {c2}\n"
            f"    else:\n"
            f"        return {p1} - {c3}"
        )
        args = [[c1 - 3], [c1], [c1 + 4]]
    elif variant == 1:
        fn = f"cond_parity_{idx}"
        fl = (
            f"fn {fn}({p1}) ->\n"
            f"    when ({p1} % 2 == 0) do\n"
            f"        give {p1} * {c2};\n"
            f"    otherwise\n"
            f"        give {p1} + {c1};\n"
            f"    end\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}):\n"
            f"    if {p1} % 2 == 0:\n"
            f"        return {p1} * {c2}\n"
            f"    else:\n"
            f"        return {p1} + {c1}"
        )
        args = [[0], [rng.randint(1, 10) * 2], [rng.randint(1, 10) * 2 + 1]]
    elif variant == 2:
        fn = f"cond_max2_{idx}"
        fl = (
            f"fn {fn}({p1}, {p2}) ->\n"
            f"    set res := {p2};\n"
            f"    when ({p1} > {p2}) do\n"
            f"        set res := {p1};\n"
            f"    end\n"
            f"    give res;\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}, {p2}):\n"
            f"    res = {p2}\n"
            f"    if {p1} > {p2}:\n"
            f"        res = {p1}\n"
            f"    return res"
        )
        args = [[5, 9], [12, 4], [7, 7]]
    elif variant == 3:
        fn = f"cond_sign_{idx}"
        fl = (
            f"fn {fn}({p1}) ->\n"
            f"    when ({p1} > 0) do\n"
            f"        give {c2};\n"
            f"    otherwise\n"
            f"        when ({p1} < 0) do\n"
            f"            give {0 - c2};\n"
            f"        otherwise\n"
            f"            give 0;\n"
            f"        end\n"
            f"    end\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}):\n"
            f"    if {p1} > 0:\n"
            f"        return {c2}\n"
            f"    else:\n"
            f"        if {p1} < 0:\n"
            f"            return {0 - c2}\n"
            f"        else:\n"
            f"            return 0"
        )
        args = [[-rng.randint(1, 15)], [0], [rng.randint(1, 15)]]
    elif variant == 4:
        fn = f"cond_div_{idx}"
        mod = rng.randint(3, 8)
        fl = (
            f"fn {fn}({p1}, {p2}) ->\n"
            f"    set s := {p1} + {p2};\n"
            f"    when (s % {mod} == 0) do\n"
            f"        give s / {mod};\n"
            f"    otherwise\n"
            f"        give s % {mod};\n"
            f"    end\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}, {p2}):\n"
            f"    s = {p1} + {p2}\n"
            f"    if s % {mod} == 0:\n"
            f"        return s / {mod}\n"
            f"    else:\n"
            f"        return s % {mod}"
        )
        args = [[mod, mod], [mod + 1, 2], [2 * mod, 0]]
    elif variant == 5:
        fn = f"cond_between_{idx}"
        lo = rng.randint(1, 10)
        hi = lo + rng.randint(5, 15)
        fl = (
            f"fn {fn}({p1}) ->\n"
            f"    when ({p1} >= {lo} and {p1} <= {hi}) do\n"
            f"        give 1;\n"
            f"    otherwise\n"
            f"        give 0;\n"
            f"    end\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}):\n"
            f"    if {p1} >= {lo} and {p1} <= {hi}:\n"
            f"        return 1\n"
            f"    else:\n"
            f"        return 0"
        )
        args = [[lo - 1], [lo], [hi + 2]]
    else:
        fn = f"cond_adjust_{idx}"
        fl = (
            f"fn {fn}({p1}, {p2}) ->\n"
            f"    set out := {p1} - {p2};\n"
            f"    when (out < 0) do\n"
            f"        set out := 0 - out;\n"
            f"    end\n"
            f"    give out + {c3};\n"
            f"end"
        )
        py = (
            f"def {fn}({p1}, {p2}):\n"
            f"    out = {p1} - {p2}\n"
            f"    if out < 0:\n"
            f"        out = 0 - out\n"
            f"    return out + {c3}"
        )
        args = [[3, 10], [10, 3], [5, 5]]

    return fn, fl, py, args


def _gen_loops(rng: random.Random, idx: int) -> tuple[str, str, str, list[list[Any]]]:
    variant = idx % 7
    iv = rng.choice(["i", "k", "t", "j"])
    acc = rng.choice(["total", "acc", "s", "res"])
    c1 = rng.randint(1, 5)
    c2 = rng.randint(2, 6)

    if variant == 0:
        fn = f"loop_sum_lin_{idx}"
        fl = (
            f"fn {fn}(n) ->\n"
            f"    set {acc} := 0;\n"
            f"    loop {iv} from 1 to n do\n"
            f"        set {acc} := {acc} + {iv} * {c1} + {c2};\n"
            f"    end\n"
            f"    give {acc};\n"
            f"end"
        )
        py = (
            f"def {fn}(n):\n"
            f"    {acc} = 0\n"
            f"    for {iv} in range(1, n + 1):\n"
            f"        {acc} = {acc} + {iv} * {c1} + {c2}\n"
            f"    return {acc}"
        )
        args = [[0], [3], [6]]
    elif variant == 1:
        fn = f"loop_sum_sq_{idx}"
        fl = (
            f"fn {fn}(n) ->\n"
            f"    set {acc} := {c1};\n"
            f"    loop {iv} from 1 to n do\n"
            f"        set {acc} := {acc} + {iv} * {iv};\n"
            f"    end\n"
            f"    give {acc};\n"
            f"end"
        )
        py = (
            f"def {fn}(n):\n"
            f"    {acc} = {c1}\n"
            f"    for {iv} in range(1, n + 1):\n"
            f"        {acc} = {acc} + {iv} * {iv}\n"
            f"    return {acc}"
        )
        args = [[1], [4], [5]]
    elif variant == 2:
        fn = f"loop_range_sum_{idx}"
        fl = (
            f"fn {fn}(lo, hi) ->\n"
            f"    set {acc} := 0;\n"
            f"    loop {iv} from lo to hi do\n"
            f"        set {acc} := {acc} + {iv};\n"
            f"    end\n"
            f"    give {acc} * {c1};\n"
            f"end"
        )
        py = (
            f"def {fn}(lo, hi):\n"
            f"    {acc} = 0\n"
            f"    for {iv} in range(lo, hi + 1):\n"
            f"        {acc} = {acc} + {iv}\n"
            f"    return {acc} * {c1}"
        )
        args = [[2, 5], [1, 1], [5, 3]]
    elif variant == 3:
        fn = f"loop_cnt_mod_{idx}"
        fl = (
            f"fn {fn}(n) ->\n"
            f"    set {acc} := 0;\n"
            f"    loop {iv} from 1 to n do\n"
            f"        when ({iv} % {c2} == 0) do\n"
            f"            set {acc} := {acc} + 1;\n"
            f"        end\n"
            f"    end\n"
            f"    give {acc};\n"
            f"end"
        )
        py = (
            f"def {fn}(n):\n"
            f"    {acc} = 0\n"
            f"    for {iv} in range(1, n + 1):\n"
            f"        if {iv} % {c2} == 0:\n"
            f"            {acc} = {acc} + 1\n"
            f"    return {acc}"
        )
        args = [[c2 - 1], [c2 * 2], [c2 * 3 + 1]]
    elif variant == 4:
        fn = f"loop_prod_{idx}"
        fl = (
            f"fn {fn}(n) ->\n"
            f"    set {acc} := 1;\n"
            f"    loop {iv} from 1 to n do\n"
            f"        set {acc} := {acc} * ({iv} + {c1 - 1});\n"
            f"    end\n"
            f"    give {acc};\n"
            f"end"
        )
        py = (
            f"def {fn}(n):\n"
            f"    {acc} = 1\n"
            f"    for {iv} in range(1, n + 1):\n"
            f"        {acc} = {acc} * ({iv} + {c1 - 1})\n"
            f"    return {acc}"
        )
        args = [[0], [3], [4]]
    elif variant == 5:
        fn = f"loop_even_sum_{idx}"
        fl = (
            f"fn {fn}(lo, hi) ->\n"
            f"    set {acc} := 0;\n"
            f"    loop {iv} from lo to hi do\n"
            f"        when ({iv} % 2 == 0) do\n"
            f"            set {acc} := {acc} + {iv};\n"
            f"        otherwise\n"
            f"            set {acc} := {acc} + {c1};\n"
            f"        end\n"
            f"    end\n"
            f"    give {acc};\n"
            f"end"
        )
        py = (
            f"def {fn}(lo, hi):\n"
            f"    {acc} = 0\n"
            f"    for {iv} in range(lo, hi + 1):\n"
            f"        if {iv} % 2 == 0:\n"
            f"            {acc} = {acc} + {iv}\n"
            f"        else:\n"
            f"            {acc} = {acc} + {c1}\n"
            f"    return {acc}"
        )
        args = [[1, 6], [2, 2], [3, 7]]
    else:
        fn = f"loop_mod_acc_{idx}"
        fl = (
            f"fn {fn}(n) ->\n"
            f"    set {acc} := 0;\n"
            f"    loop {iv} from 1 to n do\n"
            f"        set {acc} := ({acc} + {iv} * {c1}) % {c2 + 5};\n"
            f"    end\n"
            f"    give {acc};\n"
            f"end"
        )
        py = (
            f"def {fn}(n):\n"
            f"    {acc} = 0\n"
            f"    for {iv} in range(1, n + 1):\n"
            f"        {acc} = ({acc} + {iv} * {c1}) % {c2 + 5}\n"
            f"    return {acc}"
        )
        args = [[0], [4], [7]]

    return fn, fl, py, args


def _gen_compositional(rng: random.Random, idx: int) -> tuple[str, str, str, list[list[Any]]]:
    variant = idx % 8
    lst = rng.choice(["xs", "nums", "arr", "data"])
    iv = rng.choice(["i", "idx", "k"])
    acc = rng.choice(["total", "acc", "res", "s"])
    c1 = rng.randint(1, 10)
    c2 = rng.randint(2, 5)

    if variant == 0:
        fn = f"comp_list_sum_{idx}"
        fl = (
            f"fn {fn}({lst}) ->\n"
            f"    set {acc} := 0;\n"
            f"    loop {iv} from 1 to len({lst}) do\n"
            f"        set {acc} := {acc} + {lst}@{iv};\n"
            f"    end\n"
            f"    give {acc} + {c1};\n"
            f"end"
        )
        py = (
            f"def {fn}({lst}):\n"
            f"    {acc} = 0\n"
            f"    for {iv} in range(1, len({lst}) + 1):\n"
            f"        {acc} = {acc} + {lst}[{iv} - 1]\n"
            f"    return {acc} + {c1}"
        )
        args = [[[]], [[3, 5, 2]], [[-1, 4, 8, 2]]]
    elif variant == 1:
        fn = f"comp_cnt_gt_{idx}"
        fl = (
            f"fn {fn}({lst}, thresh) ->\n"
            f"    set {acc} := 0;\n"
            f"    loop {iv} from 1 to len({lst}) do\n"
            f"        when ({lst}@{iv} > thresh) do\n"
            f"            set {acc} := {acc} + 1;\n"
            f"        end\n"
            f"    end\n"
            f"    give {acc};\n"
            f"end"
        )
        py = (
            f"def {fn}({lst}, thresh):\n"
            f"    {acc} = 0\n"
            f"    for {iv} in range(1, len({lst}) + 1):\n"
            f"        if {lst}[{iv} - 1] > thresh:\n"
            f"            {acc} = {acc} + 1\n"
            f"    return {acc}"
        )
        args = [[[1, 5, 8, 3], 4], [[2, 2, 2], 5], [[], 0]]
    elif variant == 2:
        fn = f"comp_sum_even_lst_{idx}"
        fl = (
            f"fn {fn}({lst}) ->\n"
            f"    set {acc} := 0;\n"
            f"    loop {iv} from 1 to len({lst}) do\n"
            f"        when ({lst}@{iv} % 2 == 0) do\n"
            f"            set {acc} := {acc} + {lst}@{iv} * {c2};\n"
            f"        otherwise\n"
            f"            set {acc} := {acc} - {c1};\n"
            f"        end\n"
            f"    end\n"
            f"    give {acc};\n"
            f"end"
        )
        py = (
            f"def {fn}({lst}):\n"
            f"    {acc} = 0\n"
            f"    for {iv} in range(1, len({lst}) + 1):\n"
            f"        if {lst}[{iv} - 1] % 2 == 0:\n"
            f"            {acc} = {acc} + {lst}[{iv} - 1] * {c2}\n"
            f"        else:\n"
            f"            {acc} = {acc} - {c1}\n"
            f"    return {acc}"
        )
        args = [[[1, 2, 3, 4]], [[5, 7]], [[2, 6, 8]]]
    elif variant == 3:
        fn = f"comp_idx_weight_{idx}"
        fl = (
            f"fn {fn}({lst}) ->\n"
            f"    set {acc} := 0;\n"
            f"    loop {iv} from 1 to len({lst}) do\n"
            f"        set {acc} := {acc} + {iv} * {lst}@{iv};\n"
            f"    end\n"
            f"    give {acc};\n"
            f"end"
        )
        py = (
            f"def {fn}({lst}):\n"
            f"    {acc} = 0\n"
            f"    for {iv} in range(1, len({lst}) + 1):\n"
            f"        {acc} = {acc} + {iv} * {lst}[{iv} - 1]\n"
            f"    return {acc}"
        )
        args = [[[10, 20, 30]], [[2, 0, 5, 1]], [[7]]]
    elif variant == 4:
        fn = f"comp_find_max_{idx}"
        fl = (
            f"fn {fn}({lst}) ->\n"
            f"    set best := {lst}@1;\n"
            f"    loop {iv} from 2 to len({lst}) do\n"
            f"        when ({lst}@{iv} > best) do\n"
            f"            set best := {lst}@{iv};\n"
            f"        end\n"
            f"    end\n"
            f"    give best + {c1};\n"
            f"end"
        )
        py = (
            f"def {fn}({lst}):\n"
            f"    best = {lst}[0]\n"
            f"    for {iv} in range(2, len({lst}) + 1):\n"
            f"        if {lst}[{iv} - 1] > best:\n"
            f"            best = {lst}[{iv} - 1]\n"
            f"    return best + {c1}"
        )
        args = [[[-5, -2, -9]], [[3, 14, 7, 2]], [[42]]]
    elif variant == 5:
        fn = f"comp_dot_{idx}"
        fl = (
            f"fn {fn}(a, b) ->\n"
            f"    set {acc} := 0;\n"
            f"    loop {iv} from 1 to len(a) do\n"
            f"        set {acc} := {acc} + a@{iv} * b@{iv};\n"
            f"    end\n"
            f"    give {acc} - {c1};\n"
            f"end"
        )
        py = (
            f"def {fn}(a, b):\n"
            f"    {acc} = 0\n"
            f"    for {iv} in range(1, len(a) + 1):\n"
            f"        {acc} = {acc} + a[{iv} - 1] * b[{iv} - 1]\n"
            f"    return {acc} - {c1}"
        )
        args = [[[1, 2, 3], [4, 5, 6]], [[0, -2], [3, 5]], [[7], [2]]]
    elif variant == 6:
        fn = f"comp_first_match_{idx}"
        fl = (
            f"fn {fn}({lst}, target) ->\n"
            f"    set found := 0;\n"
            f"    loop {iv} from 1 to len({lst}) do\n"
            f"        when (found == 0 and {lst}@{iv} == target) do\n"
            f"            set found := {iv};\n"
            f"        end\n"
            f"    end\n"
            f"    give found;\n"
            f"end"
        )
        py = (
            f"def {fn}({lst}, target):\n"
            f"    found = 0\n"
            f"    for {iv} in range(1, len({lst}) + 1):\n"
            f"        if found == 0 and {lst}[{iv} - 1] == target:\n"
            f"            found = {iv}\n"
            f"    return found"
        )
        args = [[[4, 7, 2, 7], 7], [[1, 2, 3], 9], [[5, 6], 5]]
    else:
        fn = f"comp_lit_loop_{idx}"
        elems = [rng.randint(1, 20) for _ in range(4)]
        e_str = ", ".join(str(e) for e in elems)
        fl = (
            f"fn {fn}(cutoff) ->\n"
            f"    list {lst} := [{e_str}];\n"
            f"    set {acc} := 0;\n"
            f"    loop {iv} from 1 to len({lst}) do\n"
            f"        when ({lst}@{iv} >= cutoff) do\n"
            f"            set {acc} := {acc} + {lst}@{iv};\n"
            f"        end\n"
            f"    end\n"
            f"    give {acc};\n"
            f"end"
        )
        py = (
            f"def {fn}(cutoff):\n"
            f"    {lst} = [{e_str}]\n"
            f"    {acc} = 0\n"
            f"    for {iv} in range(1, len({lst}) + 1):\n"
            f"        if {lst}[{iv} - 1] >= cutoff:\n"
            f"            {acc} = {acc} + {lst}[{iv} - 1]\n"
            f"    return {acc}"
        )
        args = [[1], [10], [25]]

    return fn, fl, py, args


def build_train_set(rng: random.Random, total: int = TARGET_TRAIN_COUNT) -> list[dict[str, Any]]:
    specs: list[tuple[str, int, Callable[[random.Random, int], tuple[str, str, str, list[list[Any]]]]]] = [
        ("arithmetic_vars", 70, _gen_arithmetic),
        ("lists_1based", 70, _gen_lists),
        ("conditionals", 75, _gen_conditionals),
        ("loops_functions", 85, _gen_loops),
        ("compositional", total - 300, _gen_compositional),
    ]
    dataset: list[dict[str, Any]] = []
    seen_fl: set[str] = set()
    seen_fn: set[str] = set()
    counter = 1

    for category, count, gen_fn in specs:
        generated = 0
        attempt = 0
        while generated < count:
            fn_name, fl, py, args_list = gen_fn(rng, attempt)
            attempt += 1
            if fl.strip() in seen_fl or fn_name in seen_fn:
                continue
            seen_fl.add(fl.strip())
            seen_fn.add(fn_name)
            entry = _build_entry(
                entry_id=f"train_{counter:04d}",
                category=category,
                fn_name=fn_name,
                fosslang=fl,
                python_code=py,
                test_args_list=args_list,
            )
            dataset.append(entry)
            counter += 1
            generated += 1

    rng.shuffle(dataset)
    return dataset


def build_held_out_test_set() -> list[dict[str, Any]]:
    """30 hand-crafted, held-out FossLang -> Python 3 programs with zero overlap with train."""
    raw_cases: list[tuple[str, str, str, str, list[list[Any]]]] = [
        # --- Arithmetic & vars (5) ---
        (
            "arithmetic_vars",
            "calc_shipping_cost",
            """fn calc_shipping_cost(weight, rate) ->
    set base := weight * rate + 50;
    set tax := base % 7;
    give base + tax;
end""",
            """def calc_shipping_cost(weight, rate):
    base = weight * rate + 50
    tax = base % 7
    return base + tax""",
            [[2, 10], [5, 12], [0, 8]],
        ),
        (
            "arithmetic_vars",
            "eval_quadratic_mod",
            """fn eval_quadratic_mod(x, m) ->
    set sq := x * x;
    set poly := sq + 3 * x + 2;
    give poly % m;
end""",
            """def eval_quadratic_mod(x, m):
    sq = x * x
    poly = sq + 3 * x + 2
    return poly % m""",
            [[4, 7], [0, 5], [10, 9]],
        ),
        (
            "arithmetic_vars",
            "split_bill_remainder",
            """fn split_bill_remainder(amount, people) ->
    set tip := amount * 2 / 10;
    set total := amount + tip;
    give total % people;
end""",
            """def split_bill_remainder(amount, people):
    tip = amount * 2 / 10
    total = amount + tip
    return total % people""",
            [[100, 7], [50, 4], [200, 6]],
        ),
        (
            "arithmetic_vars",
            "compute_weighted_score",
            """fn compute_weighted_score(hw, exam) ->
    set part1 := hw * 3;
    set part2 := exam * 7;
    give (part1 + part2) / 10;
end""",
            """def compute_weighted_score(hw, exam):
    part1 = hw * 3
    part2 = exam * 7
    return (part1 + part2) / 10""",
            [[80, 90], [100, 50], [70, 70]],
        ),
        (
            "arithmetic_vars",
            "perimeter_minus_area",
            """fn perimeter_minus_area(w, h) ->
    set perim := 2 * (w + h);
    set area := w * h;
    give perim - area;
end""",
            """def perimeter_minus_area(w, h):
    perim = 2 * (w + h)
    area = w * h
    return perim - area""",
            [[3, 4], [2, 2], [6, 5]],
        ),
        # --- 1-based lists & length (6) ---
        (
            "lists_1based",
            "first_plus_last",
            """fn first_plus_last(items) ->
    set n := len(items);
    give items@1 + items@n;
end""",
            """def first_plus_last(items):
    n = len(items)
    return items[0] + items[n - 1]""",
            [[[10, 20, 30]], [[7]], [[-3, 4, 11]]],
        ),
        (
            "lists_1based",
            "second_element_scaled",
            """fn second_element_scaled(vals, factor) ->
    set second := vals@2;
    give second * factor + len(vals);
end""",
            """def second_element_scaled(vals, factor):
    second = vals[1]
    return second * factor + len(vals)""",
            [[[5, 8, 12], 3], [[1, 0], 10], [[9, -2, 4, 7], 2]],
        ),
        (
            "lists_1based",
            "endpoint_diff_len",
            """fn endpoint_diff_len(seq) ->
    set last_idx := len(seq);
    give seq@last_idx - seq@1;
end""",
            """def endpoint_diff_len(seq):
    last_idx = len(seq)
    return seq[last_idx - 1] - seq[0]""",
            [[[2, 5, 11]], [[15, 3]], [[9]]],
        ),
        (
            "lists_1based",
            "list_literal_middle",
            """fn list_literal_middle(delta) ->
    list table := [10, 20, 30, 40, 50];
    set mid := table@3;
    give mid + delta * table@1;
end""",
            """def list_literal_middle(delta):
    table = [10, 20, 30, 40, 50]
    mid = table[2]
    return mid + delta * table[0]""",
            [[0], [2], [-1]],
        ),
        (
            "lists_1based",
            "weighted_first_three",
            """fn weighted_first_three(readings) ->
    list weights := [2, 3, 5];
    set total := readings@1 * weights@1 + readings@2 * weights@2 + readings@3 * weights@3;
    give total;
end""",
            """def weighted_first_three(readings):
    weights = [2, 3, 5]
    total = readings[0] * weights[0] + readings[1] * weights[1] + readings[2] * weights[2]
    return total""",
            [[[1, 2, 3]], [[10, 0, 4]], [[-1, 5, 2]]],
        ),
        (
            "lists_1based",
            "safe_fourth_or_len",
            """fn safe_fourth_or_len(buf) ->
    when (len(buf) >= 4) do
        give buf@4;
    otherwise
        give len(buf);
    end
end""",
            """def safe_fourth_or_len(buf):
    if len(buf) >= 4:
        return buf[3]
    else:
        return len(buf)""",
            [[[1, 2]], [[10, 20, 30, 40]], [[5, 6, 7, 8, 9]]],
        ),
        # --- Conditionals (6) ---
        (
            "conditionals",
            "classify_temp",
            """fn classify_temp(t) ->
    when (t >= 30) do
        give 2;
    otherwise
        when (t >= 15) do
            give 1;
        otherwise
            give 0;
        end
    end
end""",
            """def classify_temp(t):
    if t >= 30:
        return 2
    else:
        if t >= 15:
            return 1
        else:
            return 0""",
            [[35], [20], [5]],
        ),
        (
            "conditionals",
            "clamp_range",
            """fn clamp_range(v, lo, hi) ->
    set out := v;
    when (v < lo) do
        set out := lo;
    end
    when (v > hi) do
        set out := hi;
    end
    give out;
end""",
            """def clamp_range(v, lo, hi):
    out = v
    if v < lo:
        out = lo
    if v > hi:
        out = hi
    return out""",
            [[-5, 0, 10], [7, 0, 10], [25, 0, 10]],
        ),
        (
            "conditionals",
            "abs_difference",
            """fn abs_difference(a, b) ->
    when (a >= b) do
        give a - b;
    otherwise
        give b - a;
    end
end""",
            """def abs_difference(a, b):
    if a >= b:
        return a - b
    else:
        return b - a""",
            [[12, 5], [3, 19], [8, 8]],
        ),
        (
            "conditionals",
            "is_divisible_by_both",
            """fn is_divisible_by_both(n, a, b) ->
    when (n % a == 0 and n % b == 0) do
        give 1;
    otherwise
        give 0;
    end
end""",
            """def is_divisible_by_both(n, a, b):
    if n % a == 0 and n % b == 0:
        return 1
    else:
        return 0""",
            [[12, 3, 4], [10, 2, 3], [30, 5, 6]],
        ),
        (
            "conditionals",
            "max_of_three_vals",
            """fn max_of_three_vals(a, b, c) ->
    set best := a;
    when (b > best) do
        set best := b;
    end
    when (c > best) do
        set best := c;
    end
    give best;
end""",
            """def max_of_three_vals(a, b, c):
    best = a
    if b > best:
        best = b
    if c > best:
        best = c
    return best""",
            [[1, 9, 4], [12, 3, 7], [-5, -2, -8]],
        ),
        (
            "conditionals",
            "parity_adjusted",
            """fn parity_adjusted(num) ->
    when (num % 2 == 0) do
        give num / 2;
    otherwise
        give num * 3 + 1;
    end
end""",
            """def parity_adjusted(num):
    if num % 2 == 0:
        return num / 2
    else:
        return num * 3 + 1""",
            [[8], [5], [0]],
        ),
        # --- Inclusive loops (6) ---
        (
            "loops_functions",
            "inclusive_range_sum",
            """fn inclusive_range_sum(start, stop) ->
    set s := 0;
    loop i from start to stop do
        set s := s + i;
    end
    give s;
end""",
            """def inclusive_range_sum(start, stop):
    s = 0
    for i in range(start, stop + 1):
        s = s + i
    return s""",
            [[1, 5], [3, 7], [4, 2]],
        ),
        (
            "loops_functions",
            "sum_of_odd_squares",
            """fn sum_of_odd_squares(n) ->
    set acc := 0;
    loop k from 1 to n do
        when (k % 2 != 0) do
            set acc := acc + k * k;
        end
    end
    give acc;
end""",
            """def sum_of_odd_squares(n):
    acc = 0
    for k in range(1, n + 1):
        if k % 2 != 0:
            acc = acc + k * k
    return acc""",
            [[5], [6], [1]],
        ),
        (
            "loops_functions",
            "count_divisible_range",
            """fn count_divisible_range(lo, hi, d) ->
    set cnt := 0;
    loop i from lo to hi do
        when (i % d == 0) do
            set cnt := cnt + 1;
        end
    end
    give cnt;
end""",
            """def count_divisible_range(lo, hi, d):
    cnt = 0
    for i in range(lo, hi + 1):
        if i % d == 0:
            cnt = cnt + 1
    return cnt""",
            [[1, 10, 3], [5, 20, 5], [1, 4, 7]],
        ),
        (
            "loops_functions",
            "factorial_inclusive",
            """fn factorial_inclusive(n) ->
    set prod := 1;
    loop i from 1 to n do
        set prod := prod * i;
    end
    give prod;
end""",
            """def factorial_inclusive(n):
    prod = 1
    for i in range(1, n + 1):
        prod = prod * i
    return prod""",
            [[0], [1], [5]],
        ),
        (
            "loops_functions",
            "alternating_sum_n",
            """fn alternating_sum_n(n) ->
    set total := 0;
    loop i from 1 to n do
        when (i % 2 == 0) do
            set total := total - i;
        otherwise
            set total := total + i;
        end
    end
    give total;
end""",
            """def alternating_sum_n(n):
    total = 0
    for i in range(1, n + 1):
        if i % 2 == 0:
            total = total - i
        else:
            total = total + i
    return total""",
            [[1], [4], [5]],
        ),
        (
            "loops_functions",
            "power_by_loop",
            """fn power_by_loop(base, exp) ->
    set res := 1;
    loop i from 1 to exp do
        set res := res * base;
    end
    give res;
end""",
            """def power_by_loop(base, exp):
    res = 1
    for i in range(1, exp + 1):
        res = res * base
    return res""",
            [[2, 0], [3, 4], [5, 2]],
        ),
        # --- Multi-feature compositional (7) ---
        (
            "compositional",
            "sum_positive_list",
            """fn sum_positive_list(nums) ->
    set total := 0;
    loop i from 1 to len(nums) do
        when (nums@i > 0) do
            set total := total + nums@i;
        end
    end
    give total;
end""",
            """def sum_positive_list(nums):
    total = 0
    for i in range(1, len(nums) + 1):
        if nums[i - 1] > 0:
            total = total + nums[i - 1]
    return total""",
            [[[-3, 4, 0, 7, -1]], [[-2, -5]], [[10, 20]]],
        ),
        (
            "compositional",
            "count_above_threshold",
            """fn count_above_threshold(scores, limit) ->
    set count := 0;
    loop i from 1 to len(scores) do
        when (scores@i >= limit) do
            set count := count + 1;
        end
    end
    give count;
end""",
            """def count_above_threshold(scores, limit):
    count = 0
    for i in range(1, len(scores) + 1):
        if scores[i - 1] >= limit:
            count = count + 1
    return count""",
            [[[40, 60, 80, 50], 60], [[1, 2, 3], 10], [[], 5]],
        ),
        (
            "compositional",
            "max_in_list",
            """fn max_in_list(arr) ->
    set best := arr@1;
    loop i from 2 to len(arr) do
        when (arr@i > best) do
            set best := arr@i;
        end
    end
    give best;
end""",
            """def max_in_list(arr):
    best = arr[0]
    for i in range(2, len(arr) + 1):
        if arr[i - 1] > best:
            best = arr[i - 1]
    return best""",
            [[[4, 19, 7, 2]], [[-10, -3, -7]], [[42]]],
        ),
        (
            "compositional",
            "min_in_list",
            """fn min_in_list(arr) ->
    set low := arr@1;
    loop i from 2 to len(arr) do
        when (arr@i < low) do
            set low := arr@i;
        end
    end
    give low;
end""",
            """def min_in_list(arr):
    low = arr[0]
    for i in range(2, len(arr) + 1):
        if arr[i - 1] < low:
            low = arr[i - 1]
    return low""",
            [[[9, 2, 15, 6]], [[-1, -8, -3]], [[11]]],
        ),
        (
            "compositional",
            "dot_product_lists",
            """fn dot_product_lists(u, v) ->
    set acc := 0;
    loop i from 1 to len(u) do
        set acc := acc + u@i * v@i;
    end
    give acc;
end""",
            """def dot_product_lists(u, v):
    acc = 0
    for i in range(1, len(u) + 1):
        acc = acc + u[i - 1] * v[i - 1]
    return acc""",
            [[[1, 2, 3], [4, 5, 6]], [[2, -3], [5, 1]], [[], []]],
        ),
        (
            "compositional",
            "first_even_index_1based",
            """fn first_even_index_1based(vals) ->
    set pos := 0;
    loop i from 1 to len(vals) do
        when (pos == 0 and vals@i % 2 == 0) do
            set pos := i;
        end
    end
    give pos;
end""",
            """def first_even_index_1based(vals):
    pos = 0
    for i in range(1, len(vals) + 1):
        if pos == 0 and vals[i - 1] % 2 == 0:
            pos = i
    return pos""",
            [[[3, 5, 8, 10]], [[1, 3, 7]], [[4, 9, 2]]],
        ),
        (
            "compositional",
            "weighted_index_total",
            """fn weighted_index_total(xs) ->
    set sum_w := 0;
    loop i from 1 to len(xs) do
        set sum_w := sum_w + i * xs@i;
    end
    give sum_w;
end""",
            """def weighted_index_total(xs):
    sum_w = 0
    for i in range(1, len(xs) + 1):
        sum_w = sum_w + i * xs[i - 1]
    return sum_w""",
            [[[10, 20, 30]], [[5, 0, 2, 1]], [[9]]],
        ),
    ]

    return [
        _build_entry(
            entry_id=f"test_{idx:03d}",
            category=cat,
            fn_name=fn_name,
            fosslang=fl,
            python_code=py,
            test_args_list=args_list,
        )
        for idx, (cat, fn_name, fl, py, args_list) in enumerate(raw_cases, start=1)
    ]


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    train_data = build_train_set(rng, TARGET_TRAIN_COUNT)
    test_data = build_held_out_test_set()

    # Ensure zero leakage between train and test
    train_fns = {item["fn_name"] for item in train_data}
    test_fns = {item["fn_name"] for item in test_data}
    overlap_fns = train_fns & test_fns
    if overlap_fns:
        raise RuntimeError(f"Function name overlap between train and test: {overlap_fns}")

    train_fl = {item["fosslang"] for item in train_data}
    test_fl = {item["fosslang"] for item in test_data}
    overlap_fl = train_fl & test_fl
    if overlap_fl:
        raise RuntimeError(f"FossLang snippet overlap between train and test: {len(overlap_fl)}")

    train_path = DATA_DIR / "train.json"
    test_path = DATA_DIR / "test.json"

    train_path.write_text(json.dumps(train_data, indent=2) + "\n", encoding="utf-8")
    test_path.write_text(json.dumps(test_data, indent=2) + "\n", encoding="utf-8")

    print(f"Generated {len(train_data)} train pairs -> {train_path}")
    print(f"Generated {len(test_data)} held-out test programs -> {test_path}")

    # Summary by category
    for label, split in (("train", train_data), ("test", test_data)):
        counts: dict[str, int] = {}
        for item in split:
            counts[item["category"]] = counts.get(item["category"], 0) + 1
        print(f"  {label} breakdown: {counts}")


if __name__ == "__main__":
    main()
