#!/usr/bin/env python3
"""Tests for jsonq."""

import json
import subprocess
import sys

PASS = 0
FAIL = 0


def run_query(input_json, query, expected=None):
    """Run a jsonq query and check the result."""
    global PASS, FAIL
    cmd = [sys.executable, "jsonq.py", query]
    proc = subprocess.run(cmd, input=json.dumps(input_json), capture_output=True, text=True)
    result = proc.stdout.strip()
    return result


def test(name, result, expected):
    """Check a test result."""
    global PASS, FAIL
    # Normalize for comparison
    try:
        r = json.loads(result)
        e = json.loads(expected) if isinstance(expected, str) else expected
        if r == e:
            PASS += 1
            print(f"  ✅ {name}")
        else:
            FAIL += 1
            print(f"  ❌ {name}")
            print(f"     Expected: {expected}")
            print(f"     Got:      {result}")
    except (json.JSONDecodeError, TypeError):
        if result == str(expected):
            PASS += 1
            print(f"  ✅ {name}")
        else:
            FAIL += 1
            print(f"  ❌ {name}")
            print(f"     Expected: {expected}")
            print(f"     Got:      {result}")


print("🧪 Running jsonq tests...\n")

# --- Path Navigation ---
print("Path Navigation:")
test("Simple field access",
     run_query({"name": "Alice", "age": 30}, ".name"),
     '"Alice"')

test("Nested field",
     run_query({"user": {"name": "Bob"}}, ".user.name"),
     '"Bob"')

test("Array index",
     run_query([10, 20, 30], ".[1]"),
     "20")

# --- Filters ---
print("\nFilters:")
test("Where greater than",
     run_query([{"n": "A", "v": 10}, {"n": "B", "v": 20}, {"n": "C", "v": 30}], "where v > 15"),
     '[{"n": "B", "v": 20}, {"n": "C", "v": 30}]')

test("Where equals",
     run_query([{"n": "A", "x": 1}, {"n": "B", "x": 2}], "where x == 1"),
     '[{"n": "A", "x": 1}]')

# --- Transformations ---
print("\nTransformations:")
test("Pick fields",
     run_query([{"a": 1, "b": 2, "c": 3}], "pick a, b"),
     '[{"a": 1, "b": 2}]')

test("Omit fields",
     run_query([{"a": 1, "b": 2, "c": 3}], "omit c"),
     '[{"a": 1, "b": 2}]')

test("Flatten",
     run_query([[1, 2], [3, 4], [5]], "flatten"),
     "[1, 2, 3, 4, 5]")

test("Keys",
     run_query({"x": 1, "y": 2}, "keys"),
     '["x", "y"]')

test("Values",
     run_query({"x": 1, "y": 2}, "values"),
     "[1, 2]")

test("Sort",
     run_query([3, 1, 2], "sort"),
     "[1, 2, 3]")

test("Reverse",
     run_query([1, 2, 3], "reverse"),
     "[3, 2, 1]")

test("Unique",
     run_query([1, 2, 2, 3, 3, 3], "unique"),
     "[1, 2, 3]")

# --- Aggregations ---
print("\nAggregations:")
test("Count",
     run_query([1, 2, 3, 4, 5], "count"),
     "5")

test("Sum",
     run_query([{"v": 10}, {"v": 20}, {"v": 30}], "sum v"),
     "60")

test("Avg",
     run_query([{"v": 10}, {"v": 20}, {"v": 30}], "avg v"),
     "20.0")

test("Min",
     run_query([{"v": 5}, {"v": 2}, {"v": 8}], "min v"),
     "2")

test("Max",
     run_query([{"v": 5}, {"v": 2}, {"v": 8}], "max v"),
     "8")

# --- Chained Operations ---
print("\nChained Operations:")
test("Path + where + pick",
     run_query(
         {"users": [{"name": "Alice", "age": 30}, {"name": "Bob", "age": 20}]},
         ".users | where age >= 25 | pick name"
     ),
     '[{"name": "Alice"}]')

test("Sort + reverse",
     run_query([3, 1, 4, 1, 5], "sort | reverse"),
     "[5, 4, 3, 1, 1]")

test("Flatten + unique + sort",
     run_query([[3, 1], [2, 1], [3, 2]], "flatten | unique | sort"),
     "[1, 2, 3]")

# --- Summary ---
print(f"\n{'='*40}")
print(f"Results: {PASS} passed, {FAIL} failed, {PASS + FAIL} total")
if FAIL == 0:
    print("🎉 All tests passed!")
else:
    print("⚠️  Some tests failed")
    sys.exit(1)
