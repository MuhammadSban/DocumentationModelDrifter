# Inputs and outputs of the function that generates the Structural Model

```python
def generate_structural(files: dict[str, str], verbosity: int = FULL) -> dict
```

The function reads Python, standalone JavaScript, Go, PHP, Ruby and Lua source and returns the structural model of that code. It is a pure function: it runs no git, network, clock or randomness, so the same files always give the same model.

`verbosity` is a level from 1 to 4 that says how much of the code the model describes, read from `scope.json`'s `verbosity` key. 4, the default, is every node kind and every attribute below, which is what this function returned before the parameter existed. Each lower level keeps everything the level below it keeps: 3 drops `async`, `decorators` and `params`; 2 drops the `function` and `method` nodes with them; 1 drops the `class` nodes and the `inherits` edges too, leaving the modules and the imports between them. The ladder is tabulated in `docs/diagrams/models-folder.md`.

## Input

### JavaScript support

Standalone `.js`, `.mjs`, `.cjs` and `.jsx` files use the same node and edge kinds. Their module IDs are `./` followed by the repository path including its extension; unlike Python's dotted IDs, these contain a slash, preventing cross-language collisions. `file` always stays the original repository-relative path.

The adapter reads declared functions, variable-bound function expressions and arrows, classes, class methods and arrow-function fields. Async flags are retained, defaults are omitted from parameters, rest parameters use `...name`, and destructuring patterns have normalized spacing. An anonymous default export uses the name `default`. JSX is parsed but component-use edges are not invented.

Relative ES imports, re-exports and literal CommonJS `require` bindings create edges to in-scope JavaScript files. Exact file paths win; extension and directory-index candidates resolve only when there is exactly one match. Direct named/default export aliases support inheritance resolution. External packages, computed imports, bundler aliases and transitive re-export inheritance are not resolved. No analyzed code is installed or executed.

### Go support

Each `.go` file has a module ID such as `./shop/order.go`. Top-level structs use the existing `class` node kind. Named functions and receiver methods use `function` and `method`, respectively. A method's name includes the receiver type, such as `./shop/order.go:Order.Cancel`. Parameters retain their source names in order. The first file-level `init` uses its plain name, and subsequent declarations get suffixes `#2`, `#3` and so on. This slice covers struct, function and method definitions. Interfaces and embedded types have no edges, and Go package imports are deferred under O3.

A proposed Go scope excludes `*_test.go`, Go filenames with a `.spec.` or `.test.` segment, and Go files under `test`, `tests`, `spec`, `fixtures`, `examples`, `testdata`, `vendor`, `deps` or `third_party` at any depth. Committed scopes may include those files. Go syntax errors identify the file and line and say it can be excluded in `scope.json`.

### PHP support

Each `.php` file uses a module ID such as `./shop/order.php`. Named classes and interfaces use the `class` kind. The model records named functions and methods declared at file or namespace level, with parameter names in source order. Namespace-qualified names appear in IDs such as `./shop/order.php:Shop\Order.cancel`.

Literal relative `include`, `include_once`, `require` and `require_once` statements form `imports` edges to in-scope PHP files. Exact paths are resolved from the importing file's directory. An `extends` clause forms an `inherits` edge when its namespace and class alias resolve to one in-scope class or interface. The initial slice covers declared structure and these local relationships.

A proposed PHP scope excludes PHP files under the same M1 directories listed for Go and PHP filenames with a `.spec.` or `.test.` segment. A PHP syntax error in a committed scope produces `PARSE_FAILED` with the file, line and guidance on excluding it in `scope.json`. The pinned WordPress corpus test verifies this response for `wp-includes/php-compat/readonly.php`, then explicitly excludes that one file from its fixture scope to check the rest of the repository.

### Ruby support

Each `.rb` file uses a module ID such as `./shop/order.rb`. Named Ruby classes and modules use the `class` kind. Direct declarations use dot-separated names such as `Shop.Order`. Methods declared with `def self.find` or inside `class << self` use `Shop.Order.self.find`. An instance method uses `Shop.Order.find`. Reopening an owner preserves its methods, and repeating one method in a file keeps the last definition of that ID. The signature records the named parameters in source order.

A receiverless `require_relative` with a literal path resolves from the importing file's directory. Extensionless paths resolve to `.rb`. An inheritance edge uses the closest lexical constant path that has a definition, provided the match is unique in scope. An explicit `::` starts the lookup at the root. The model covers direct named declarations, these static relations and the singleton methods of a named lexical owner.

A proposed Ruby scope applies the M1 directory and filename exclusions listed for PHP and also excludes `*_spec.rb` and `*_test.rb`. A Ruby syntax error in a committed scope produces `PARSE_FAILED` with the file, line and guidance on excluding it in `scope.json`.

### Lua support

Each `.lua` file uses a module ID such as `./shop/order.lua`. The model records file-level named functions, table methods, and function literals assigned directly to a single name or table field. It records named parameters and `...` in source order. Dot and colon declarations of the same table field use the same method ID, such as `./shop/order.lua:Order.cancel`. A repeated name keeps its last definition. Table owners appear in the method IDs.

A bare `require` with one literal dotted name creates an `imports` edge when the name matches exactly one in-scope Lua file. For example, `shop.base` can match a path ending in `shop/base.lua` or `shop/base/init.lua`. A proposed Lua scope applies the M1 directory and filename exclusions listed for PHP. A Lua syntax error in a committed scope produces `PARSE_FAILED` with the file, line and guidance on excluding it in `scope.json`.

### What it is

`files` holds the code at one commit.

It is a **dict** with one entry per supported source file:

- The **key** is the **file's path**, relative to the repository root, with `/` separators
(for example `src/shop/orders.py`).
- The **value** is the **file's** full **text**.

`scope.json` in `/models` decides which files are in scope. New scopes start with `**/*.py` outside `tests/` and add eligible JavaScript, Go, PHP, Ruby and Lua paths when those languages are present.

Direct callers can provide source text. The orchestrator parses each file once before sharing an extraction snapshot with the structural and behavioral generators. A syntax error stops with `PARSE_FAILED`, naming the file and line.

### Example

A repository with four Python files:

```python
# src/shop/__init__.py   (empty)

# src/shop/models.py
class Base:
    def save(self): ...

# src/shop/payments.py
def charge(amount, *, currency="USD"): ...

# src/shop/orders.py
from shop.models import Base
from shop import payments

class Order(Base):
    def cancel(self, reason=None):
        payments.charge(0)
```

reaches the generator as:

```python
files = {
    "src/shop/__init__.py": "",
    "src/shop/models.py": "class Base:\n    def save(self): ...\n",
    "src/shop/payments.py": 'def charge(amount, *, currency="USD"): ...\n',
    "src/shop/orders.py": (
        "from shop.models import Base\n"
        "from shop import payments\n"
        "\n"
        "class Order(Base):\n"
        "    def cancel(self, reason=None):\n"
        "        payments.charge(0)\n"
    ),
}
```

## Output

### What it is

The output is the structural model: a graph of what exists in the code and how the parts relate.

The tool writes it to `models/structural.json` and compares it with the committed copy.

```json
{
  "edges": [ ... ],
  "nodes": [ ... ],
  "schema_version": 1
}
```

`nodes` are the parts of the code. Each has an `id`, a `kind` and the `file` it comes from.

These are the possible kinds of nodes:

| kind | One per | Extra fields |
| --- | --- | --- |
| `module` | supported source file | none |
| `class` | class defined directly in a module or class body | none |
| `function` | function defined directly in a module body | `async`, `decorators`, `params` |
| `method` | function defined directly in a class body | `async`, `decorators`, `params` |

**Module ids** are the path to the file. It is represented:

- without `.py`, 
- with `/` turned into `.`,
- with a leading `src/` dropped from files below it (`src/__init__.py` itself is `src`), and
- with a trailing `.__init__` dropped, so a package's `__init__.py` has the package's id (`src/shop/__init__.py` is `shop`).

A root-level `__init__.py` is `__init__`. Only `src/` is dropped: code under any other folder keeps it in its id (`Source/pkg/mod.py` is `Source.pkg.mod`).

An import is matched against those ids by name, or by the one id that ends in it: an import of `pkg.mod` finds `Source.pkg.mod`, because that root is what sits on the import path when the code runs. Only a dotted name is matched that way, so `import json` never reaches a `utils/json.py`, and only a single match counts, so an ambiguous import gives no edge. Ids are unaffected: this decides edges only.

No two files share a module id. The one clash these rules leave, a root `src.py` beside `src/__init__.py`, is not supported.

**Class, function and method** ids are `<module>:<qualified name>`, for example `shop.orders:Order.cancel`.

`edges` are the relations between nodes. 

Each has an `id`, a `kind`, a `source`, a `target` and the `file` of its source. 

The id is `<kind>:<source>-><target>`.

These are the possible kinds of edges:

| kind | From and to |
| --- | --- |
| `imports` | a module imports another module of this repository |
| `inherits` | a class inherits from another class of this repository |

Calls are not edges in `schema_version` 1. Adding them is `schema_version` 2, and it changes every committed `structural.json`, the model fixture's included.

Links to external libraries are dropped. A base class from outside the repository, such as `ValueError` or `enum.Enum`, gives no `inherits` edge, so changing `class E(ValueError)` to `class E(Exception)` is not drift.

`nodes` and `edges` are each sorted by `id`. 

The file has sorted keys, 2-space indent, LF line endings and one trailing newline, so the same code always gives the same bytes. 

There are no line numbers, so moving code is not a change.

### Example

For the input above, `models/structural.json` is below. `Order.cancel`'s call to `payments.charge` gives no edge.

```json
{
  "edges": [
    {
      "file": "src/shop/orders.py",
      "id": "imports:shop.orders->shop.models",
      "kind": "imports",
      "source": "shop.orders",
      "target": "shop.models"
    },
    {
      "file": "src/shop/orders.py",
      "id": "imports:shop.orders->shop.payments",
      "kind": "imports",
      "source": "shop.orders",
      "target": "shop.payments"
    },
    {
      "file": "src/shop/orders.py",
      "id": "inherits:shop.orders:Order->shop.models:Base",
      "kind": "inherits",
      "source": "shop.orders:Order",
      "target": "shop.models:Base"
    }
  ],
  "nodes": [
    {
      "file": "src/shop/__init__.py",
      "id": "shop",
      "kind": "module"
    },
    {
      "file": "src/shop/models.py",
      "id": "shop.models",
      "kind": "module"
    },
    {
      "file": "src/shop/models.py",
      "id": "shop.models:Base",
      "kind": "class"
    },
    {
      "async": false,
      "decorators": [],
      "file": "src/shop/models.py",
      "id": "shop.models:Base.save",
      "kind": "method",
      "params": [
        "self"
      ]
    },
    {
      "file": "src/shop/orders.py",
      "id": "shop.orders",
      "kind": "module"
    },
    {
      "file": "src/shop/orders.py",
      "id": "shop.orders:Order",
      "kind": "class"
    },
    {
      "async": false,
      "decorators": [],
      "file": "src/shop/orders.py",
      "id": "shop.orders:Order.cancel",
      "kind": "method",
      "params": [
        "self",
        "reason"
      ]
    },
    {
      "file": "src/shop/payments.py",
      "id": "shop.payments",
      "kind": "module"
    },
    {
      "async": false,
      "decorators": [],
      "file": "src/shop/payments.py",
      "id": "shop.payments:charge",
      "kind": "function",
      "params": [
        "amount",
        "*",
        "currency"
      ]
    }
  ],
  "schema_version": 1
}
```
