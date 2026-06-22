# jsonq

**A lightweight CLI tool for querying, filtering, and transforming JSON data from the command line.**

`jsonq` lets you pipe JSON data through a chain of filters and transformations using an intuitive query syntax — no complex expressions or nested brackets required.

## Features

- 🔍 **Query** JSON objects and arrays with simple dot-notation paths
- 🎯 **Filter** arrays by conditions (`where`, `select`)
- 🔄 **Transform** data with `pick`, `omit`, `flatten`, `keys`, `values`
- 📊 **Aggregate** with `count`, `sum`, `min`, `max`, `avg`
- 🎨 **Pretty-print** with syntax highlighting
- 📁 **Read from** files, stdin, or URLs
- ⚡ **Fast** — pure Python, zero dependencies

## Installation

```bash
# Clone and install
git clone https://github.com/Jerrytriple8/jsonq.git
cd jsonq
pip install -e .

# Or just run directly
python jsonq.py --help
```

## Quick Start

```bash
# Query a field from JSON
echo '{"name":"Alice","age":30}' | jsonq '.name'
# → "Alice"

# Filter an array
echo '[{"name":"Alice","age":30},{"name":"Bob","age":25}]' | jsonq 'where age > 27'
# → [{"name": "Alice", "age": 30}]

# Pick specific fields
cat data.json | jsonq 'pick name, age'

# Count items in an array
cat data.json | jsonq 'count'
# → 42

# Chain operations
cat users.json | jsonq '.users | where active == true | pick name, email | sort name'
```

## Query Syntax

### Path Navigation
```
.field           → Access object field
.field.subfield  → Nested access
.[0]             → Array index
.[*]             → All array elements
```

### Filters
```
where <condition>     → Filter array elements
  Operators: ==, !=, >, <, >=, <=, contains, starts, ends
select <fields>       → Alias for pick
```

### Transformations
```
pick field1, field2   → Keep only listed fields
omit field1, field2   → Remove listed fields
flatten               → Flatten nested arrays
keys                  → Get object keys
values                → Get object values
sort [field]          → Sort array (optionally by field)
reverse               → Reverse array
unique                → Remove duplicates
group <field>         → Group by field value
```

### Aggregations
```
count                 → Count elements
sum <field>           → Sum numeric field
avg <field>           → Average numeric field
min <field>           → Minimum value
max <field>           → Maximum value
```

### Output
```
pretty                → Pretty-print with indentation
compact               → Compact single-line output
csv                   → Output as CSV
table                 → Output as ASCII table
```

## Examples

### Working with APIs
```bash
# Fetch and query a REST API
curl -s https://api.github.com/users/octocat/repos | jsonq '.[*].name | sort'

# Get specific data from an API response
curl -s https://jsonplaceholder.typicode.com/users | jsonq 'where id < 5 | pick name, email | table'
```

### Log Analysis
```bash
# Extract error entries from JSON logs
cat app.log | jsonq 'where level == "error" | pick timestamp, message'

# Count events by type
cat events.json | jsonq 'group type | keys'
```

### Data Transformation
```bash
# Convert JSON array to CSV
cat products.json | jsonq 'pick name, price, category | csv'

# Flatten and deduplicate
cat nested.json | jsonq 'flatten | unique | sort'
```

## Usage Reference

```
jsonq [OPTIONS] [QUERY]

Arguments:
  QUERY              Query expression (pipe-separated operations)

Options:
  -f, --file PATH    Read JSON from file instead of stdin
  -u, --url URL      Fetch JSON from URL
  -o, --output PATH  Write output to file
  -r, --raw          Output raw strings (no quotes)
  -c, --compact      Compact output (no pretty-printing)
  -q, --quiet        Suppress errors, exit silently
  -h, --help         Show this help message
  -v, --version      Show version
```

## Pipe Chaining

Operations are chained with the `|` pipe operator within the query string:

```bash
cat data.json | jsonq '.users | where age >= 18 | sort name | pick name, email | table'
```

This reads `.users` from the JSON, filters adults, sorts by name, keeps only name and email, then formats as a table.

## License

MIT License — see [LICENSE](LICENSE) for details.
