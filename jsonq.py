#!/usr/bin/env python3
"""
jsonq - A lightweight CLI tool for querying, filtering, and transforming JSON data.

Usage:
    echo '{"name":"Alice"}' | jsonq '.name'
    cat data.json | jsonq 'where age > 25 | pick name, email | table'
    jsonq -f data.json '.users | count'
"""

import argparse
import csv
import io
import json
import operator
import re
import sys
import urllib.request
from functools import reduce

__version__ = "1.0.0"


class JsonQError(Exception):
    """Custom error for jsonq operations."""
    pass


# ─── Operators ───────────────────────────────────────────────────────────────

OPERATORS = {
    "==": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    "<": operator.lt,
    ">=": operator.ge,
    "<=": operator.le,
}


def op_contains(a, b):
    return str(b) in str(a)


def op_starts(a, b):
    return str(a).startswith(str(b))


def op_ends(a, b):
    return str(a).endswith(str(b))


STRING_OPS = {
    "contains": op_contains,
    "starts": op_starts,
    "ends": op_ends,
}


# ─── Path Navigation ────────────────────────────────────────────────────────

def navigate_path(data, path):
    """Navigate a dot-notation path like '.users[0].name'."""
    if not path or path == ".":
        return data

    # Remove leading dot
    if path.startswith("."):
        path = path[1:]

    parts = re.split(r'\.(?![^\[]*\])', path)

    current = data
    for part in parts:
        if not part:
            continue

        # Handle array index: [0], [*]
        array_match = re.match(r'^(\w+)?\[(\d+|\*)\]$', part)
        if array_match:
            field, index = array_match.groups()
            if field:
                if isinstance(current, dict) and field in current:
                    current = current[field]
                else:
                    raise JsonQError(f"Field '{field}' not found")

            if not isinstance(current, list):
                raise JsonQError(f"Expected array for index access, got {type(current).__name__}")

            if index == "*":
                return current  # Return all elements
            else:
                idx = int(index)
                if idx >= len(current):
                    raise JsonQError(f"Index {idx} out of range (length {len(current)})")
                current = current[idx]
        elif isinstance(current, dict):
            if part not in current:
                raise JsonQError(f"Field '{part}' not found in object")
            current = current[part]
        elif isinstance(current, list):
            try:
                idx = int(part)
                current = current[idx]
            except (ValueError, IndexError):
                raise JsonQError(f"Cannot access '{part}' on array")
        else:
            raise JsonQError(f"Cannot navigate into {type(current).__name__}")

    return current


# ─── Filters ─────────────────────────────────────────────────────────────────

def parse_value(val_str):
    """Parse a value string into a Python type."""
    val_str = val_str.strip()
    if val_str.lower() == "true":
        return True
    if val_str.lower() == "false":
        return False
    if val_str.lower() == "null" or val_str.lower() == "none":
        return None
    # Try number
    try:
        return int(val_str)
    except ValueError:
        pass
    try:
        return float(val_str)
    except ValueError:
        pass
    # String (strip quotes if present)
    if (val_str.startswith('"') and val_str.endswith('"')) or \
       (val_str.startswith("'") and val_str.endswith("'")):
        return val_str[1:-1]
    return val_str


def apply_where(data, condition):
    """Filter array elements by condition."""
    if not isinstance(data, list):
        raise JsonQError("'where' requires an array input")

    # Parse condition: field operator value
    for op_name in ["!=", ">=", "<=", "==", ">", "<"]:
        if op_name in condition:
            parts = condition.split(op_name, 1)
            field = parts[0].strip()
            value = parse_value(parts[1])
            op_func = OPERATORS[op_name]
            return [item for item in data
                    if isinstance(item, dict) and field in item
                    and op_func(item[field], value)]

    # String operators
    for op_name in ["contains", "starts", "ends"]:
        pattern = f" {op_name} "
        if pattern in condition:
            parts = condition.split(pattern, 1)
            field = parts[0].strip()
            value = parse_value(parts[1])
            op_func = STRING_OPS[op_name]
            return [item for item in data
                    if isinstance(item, dict) and field in item
                    and op_func(item[field], value)]

    raise JsonQError(f"Invalid where condition: {condition}")


# ─── Transformations ────────────────────────────────────────────────────────

def apply_pick(data, fields_str):
    """Keep only specified fields."""
    fields = [f.strip() for f in fields_str.split(",")]
    if isinstance(data, list):
        return [{f: item.get(f) for f in fields if f in item} for item in data if isinstance(item, dict)]
    elif isinstance(data, dict):
        return {f: data[f] for f in fields if f in data}
    raise JsonQError("'pick' requires object or array input")


def apply_omit(data, fields_str):
    """Remove specified fields."""
    fields = [f.strip() for f in fields_str.split(",")]
    if isinstance(data, list):
        return [{k: v for k, v in item.items() if k not in fields} for item in data if isinstance(item, dict)]
    elif isinstance(data, dict):
        return {k: v for k, v in data.items() if k not in fields}
    raise JsonQError("'omit' requires object or array input")


def apply_flatten(data):
    """Flatten nested arrays."""
    if not isinstance(data, list):
        raise JsonQError("'flatten' requires an array input")
    result = []
    for item in data:
        if isinstance(item, list):
            result.extend(apply_flatten(item))
        else:
            result.append(item)
    return result


def apply_keys(data):
    """Get object keys."""
    if isinstance(data, dict):
        return list(data.keys())
    raise JsonQError("'keys' requires an object input")


def apply_values(data):
    """Get object values."""
    if isinstance(data, dict):
        return list(data.values())
    raise JsonQError("'values' requires an object input")


def apply_sort(data, field=None):
    """Sort array, optionally by field."""
    if not isinstance(data, list):
        raise JsonQError("'sort' requires an array input")
    if field:
        return sorted(data, key=lambda x: x.get(field, "") if isinstance(x, dict) else x)
    return sorted(data, key=lambda x: str(x))


def apply_reverse(data):
    """Reverse array."""
    if not isinstance(data, list):
        raise JsonQError("'reverse' requires an array input")
    return list(reversed(data))


def apply_unique(data):
    """Remove duplicates."""
    if not isinstance(data, list):
        raise JsonQError("'unique' requires an array input")
    seen = []
    result = []
    for item in data:
        key = json.dumps(item, sort_keys=True) if isinstance(item, (dict, list)) else item
        if key not in seen:
            seen.append(key)
            result.append(item)
    return result


def apply_group(data, field):
    """Group array by field value."""
    if not isinstance(data, list):
        raise JsonQError("'group' requires an array input")
    groups = {}
    for item in data:
        if isinstance(item, dict) and field in item:
            key = str(item[field])
            groups.setdefault(key, []).append(item)
    return groups


# ─── Aggregations ────────────────────────────────────────────────────────────

def apply_count(data):
    """Count elements."""
    if isinstance(data, (list, dict)):
        return len(data)
    return 1


def apply_sum(data, field):
    """Sum a numeric field across array elements."""
    if not isinstance(data, list):
        raise JsonQError("'sum' requires an array input")
    return sum(item.get(field, 0) for item in data if isinstance(item, dict))


def apply_avg(data, field):
    """Average a numeric field."""
    if not isinstance(data, list):
        raise JsonQError("'avg' requires an array input")
    values = [item[field] for item in data if isinstance(item, dict) and field in item]
    if not values:
        return 0
    return sum(values) / len(values)


def apply_min(data, field):
    """Minimum value of a field."""
    if not isinstance(data, list):
        raise JsonQError("'min' requires an array input")
    values = [item[field] for item in data if isinstance(item, dict) and field in item]
    return min(values) if values else None


def apply_max(data, field):
    """Maximum value of a field."""
    if not isinstance(data, list):
        raise JsonQError("'max' requires an array input")
    values = [item[field] for item in data if isinstance(item, dict) and field in item]
    return max(values) if values else None


# ─── Output Formatting ──────────────────────────────────────────────────────

def format_table(data):
    """Format data as ASCII table."""
    if isinstance(data, list) and data and isinstance(data[0], dict):
        headers = list(data[0].keys())
        col_widths = {h: len(h) for h in headers}
        for row in data:
            for h in headers:
                val = str(row.get(h, ""))
                col_widths[h] = max(col_widths[h], len(val))

        # Build table
        sep = "+" + "+".join("-" * (col_widths[h] + 2) for h in headers) + "+"
        header_row = "|" + "|".join(f" {h:<{col_widths[h]}} " for h in headers) + "|"

        lines = [sep, header_row, sep]
        for row in data:
            line = "|" + "|".join(f" {str(row.get(h, '')):<{col_widths[h]}} " for h in headers) + "|"
            lines.append(line)
        lines.append(sep)
        return "\n".join(lines)
    else:
        return json.dumps(data, indent=2)


def format_csv_output(data):
    """Format data as CSV."""
    if isinstance(data, list) and data and isinstance(data[0], dict):
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)
        return output.getvalue()
    elif isinstance(data, dict):
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["key", "value"])
        for k, v in data.items():
            writer.writerow([k, v])
        return output.getvalue()
    return str(data)


# ─── Query Parser ────────────────────────────────────────────────────────────

def parse_operations(query):
    """Parse a pipe-separated query string into operations."""
    ops = []
    parts = query.split("|")
    for part in parts:
        part = part.strip()
        if not part:
            continue
        ops.append(part)
    return ops


def execute_operation(data, op):
    """Execute a single operation on the data."""
    op_lower = op.strip()

    # Path navigation (starts with .)
    if op_lower.startswith("."):
        return navigate_path(data, op_lower)

    # Where filter
    if op_lower.startswith("where "):
        condition = op_lower[6:]
        return apply_where(data, condition)

    # Select (alias for pick)
    if op_lower.startswith("select "):
        return apply_pick(data, op_lower[7:])

    # Pick
    if op_lower.startswith("pick "):
        return apply_pick(data, op_lower[5:])

    # Omit
    if op_lower.startswith("omit "):
        return apply_omit(data, op_lower[5:])

    # Flatten
    if op_lower == "flatten":
        return apply_flatten(data)

    # Keys
    if op_lower == "keys":
        return apply_keys(data)

    # Values
    if op_lower == "values":
        return apply_values(data)

    # Sort
    if op_lower.startswith("sort"):
        field = op_lower[4:].strip() if len(op_lower) > 4 else None
        return apply_sort(data, field if field else None)

    # Reverse
    if op_lower == "reverse":
        return apply_reverse(data)

    # Unique
    if op_lower == "unique":
        return apply_unique(data)

    # Group
    if op_lower.startswith("group "):
        field = op_lower[6:].strip()
        return apply_group(data, field)

    # Count
    if op_lower == "count":
        return apply_count(data)

    # Sum
    if op_lower.startswith("sum "):
        return apply_sum(data, op_lower[4:].strip())

    # Avg
    if op_lower.startswith("avg "):
        return apply_avg(data, op_lower[4:].strip())

    # Min
    if op_lower.startswith("min "):
        return apply_min(data, op_lower[4:].strip())

    # Max
    if op_lower.startswith("max "):
        return apply_max(data, op_lower[4:].strip())

    # Output formats (handled at top level)
    if op_lower in ("pretty", "compact", "csv", "table"):
        return ("__format__", op_lower, data)

    raise JsonQError(f"Unknown operation: {op}")


def execute_query(data, query):
    """Execute a full query (chain of operations)."""
    operations = parse_operations(query)
    current = data
    output_format = None

    for op in operations:
        result = execute_operation(current, op)
        if isinstance(result, tuple) and len(result) == 3 and result[0] == "__format__":
            output_format = result[1]
            current = result[2]
        else:
            current = result

    return current, output_format


# ─── Main ────────────────────────────────────────────────────────────────────

def load_input(args):
    """Load JSON from file, URL, or stdin."""
    if args.file:
        with open(args.file, "r") as f:
            return json.load(f)
    elif args.url:
        with urllib.request.urlopen(args.url) as response:
            return json.loads(response.read().decode())
    elif not sys.stdin.isatty():
        return json.load(sys.stdin)
    else:
        print("Error: No input. Pipe JSON data or use -f/-u flags.", file=sys.stderr)
        print("Example: echo '{\"name\":\"test\"}' | jsonq '.name'", file=sys.stderr)
        sys.exit(1)


def format_output(data, output_format, raw=False, compact=False):
    """Format the final output."""
    if output_format == "table":
        return format_table(data)
    elif output_format == "csv":
        return format_csv_output(data)
    elif output_format == "compact" or compact:
        if isinstance(data, str) and raw:
            return data
        return json.dumps(data, separators=(",", ":"))
    elif output_format == "pretty":
        return json.dumps(data, indent=2)
    else:
        # Default: pretty for complex, raw for simple
        if isinstance(data, str) and raw:
            return data
        if isinstance(data, (dict, list)):
            return json.dumps(data, indent=2)
        elif isinstance(data, str):
            if raw:
                return data
            return json.dumps(data)
        else:
            return str(data)


def main():
    parser = argparse.ArgumentParser(
        prog="jsonq",
        description="Lightweight CLI for JSON querying, filtering, and transforming",
        epilog='Examples:\n'
               '  echo \'{"name":"Alice"}\' | jsonq \'.name\'\n'
               '  cat data.json | jsonq \'where age > 25 | pick name | table\'\n'
               '  jsonq -f data.json \'.users | count\'\n',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("query", nargs="?", default=None, help="Query expression")
    parser.add_argument("-f", "--file", help="Read JSON from file")
    parser.add_argument("-u", "--url", help="Fetch JSON from URL")
    parser.add_argument("-o", "--output", help="Write output to file")
    parser.add_argument("-r", "--raw", action="store_true", help="Output raw strings")
    parser.add_argument("-c", "--compact", action="store_true", help="Compact output")
    parser.add_argument("-q", "--quiet", action="store_true", help="Suppress errors")
    parser.add_argument("-v", "--version", action="version", version=f"jsonq {__version__}")

    args = parser.parse_args()

    try:
        data = load_input(args)

        if args.query:
            data, output_format = execute_query(data, args.query)
        else:
            output_format = None

        result = format_output(data, output_format, raw=args.raw, compact=args.compact)

        if args.output:
            with open(args.output, "w") as f:
                f.write(result + "\n")
        else:
            print(result)

    except json.JSONDecodeError as e:
        if not args.quiet:
            print(f"Error: Invalid JSON input — {e}", file=sys.stderr)
        sys.exit(1)
    except JsonQError as e:
        if not args.quiet:
            print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        if not args.quiet:
            print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
