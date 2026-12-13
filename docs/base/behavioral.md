# Inputs and outputs of the function that generates the Behavioral Model

```python
def generate_behavioral(files: dict[str, str]) -> dict
```

The function reads Python, JavaScript and Go source code and returns the inferred states and transitions. The same input files always produce the same model.

The shared parity fixtures recover all nine expected transitions with zero extras in each of Python, JavaScript and Go. E33 adds structural adapters for PHP, Ruby and Lua. In `v1.3.0` those files contribute structural elements and contribute no states or transitions. Behavioral adapters for those languages are follow-up work under O4. Each behavioral adapter supplies the ordered statements the shared miner needs. [Parity fixtures](../../tests/behavioral/test_language_parity.py) · [Language rollout evidence](../reports/phase6/evidence/language-rollout-follow-up.md) · [Shared behavioral model ruling](../decisions/RULED/O4-behavioral-models-are-inherited.md)

The generator writes `schema_version` 1 for string-only output, including an empty model, and 2 when a state has a Boolean value. Readers accept both. The ID scheme preserves the JSON type of the value, so `true` and `"true"` are distinct and existing string IDs stay stable. Snippet goldens in `tests/behavioral/test_behavioral_model.py` lock the v1 output. The Boolean reducer regression checks v2 against the schema, and the drift check compares both versions by element ID. Expanding which source patterns are recognized may add elements and requires regenerating affected baselines. The spec wins where this file disagrees with it.

## Input

The generator receives the same in-scope, repository-relative source paths and file contents as the structural generator. The orchestrator shares one parse of each file between the generators.

### JavaScript support

JavaScript uses the same narrow state miner after syntax normalization. `this` becomes `self`, so a class's `this.status` is stored as `self.status` and its methods share the existing class-machine convention. Class methods and variable-bound functions keep the JavaScript module ID, including its `./` prefix and extension. Dictionary keys use the existing literal-key support.

A plain dot property on a local JavaScript object, such as `session.state`, uses the same state
identity as `session['state']`. A method call on the tracked object exposes it as the receiver,
so it ends state tracking in a `try` body just as passing the whole object does.

Literal string and Boolean comparisons using `===` or `==` normalize to the same state equality; `!==` and `!=` support the existing negative exit-guard rule. `&&` uses the same named-condition rule as Python's `and`. This abstraction does not model JavaScript coercion or detect an equality-operator-only change. `console.log` uses the existing observational logging convention. Unknown syntax and side effects remain barriers; conditions inside loops and try blocks, enums and arbitrary data-flow are not inferred.

### Go support

Go uses the same guard rules for direct fields on a stable pointer receiver and for named parameters. A receiver field such as `job.status` becomes `self.status`. Its machine is the receiver type and its trigger is the structural ID of the method that writes it. The Go module ID retains the repository path and `.go` extension.

The miner reads explicit `==` and `!=` comparisons, `if` and `else if`, early returns, and single assignments. State values can be string and Boolean literals or unshadowed same-file constants with supported literal initializers. Raw strings and common interpreted string escapes are supported. Calls in a guard or before a guarded write, rebinding the receiver, and unresolved state values limit what the miner can infer. Value-receiver writes, switches and cross-file constant resolution are outside these rules.

## Output

The tool writes it to `models/behavioral.json` and compares it with the committed copy by element id.

```json
{
  "schema_version": 1,
  "states": [ ... ],
  "transitions": [ ... ]
}
```

No other top-level keys. `states` and `transitions` are each sorted by `id`. [`Source/models/behavioral.schema.json`](../../Source/models/behavioral.schema.json) is this format as a JSON Schema: a committed `behavioral.json` that breaks it gives INVALID_MODELS naming the file. The file has sorted keys, 2-space indent, non-ASCII kept as is, LF line endings and one trailing newline.

### Kinds

| kind | One per | Fields |
| --- | --- | --- |
| `state` | value one variable of one machine takes | `file`, `id`, `kind`, `machine`, `value`, `variable` |
| `transition` | function or method moving a variable from one value to another | `file`, `guard`, `id`, `kind`, `source`, `target`, `trigger` |

- `variable` is a local name (`status`), a direct `self` attribute (`self.status`), or a literal string-key access rooted in either (`session['state']`, `self.data['state']`). Dictionary keys are normalized with Python's `repr`, so changing quote style does not change an id.
- `machine` groups states. For `self.<attr>` it is the class's structural id (`shop.orders:Order`), so every method of the class shares one machine. For a local name it is the function's structural id, so two functions never share states.
- `value` is a literal string, including the underlying string of a recognized enum member, or a JSON Boolean in v2.
- `trigger` is the structural id of the function or method (`module:qualname`, as in `structure.md`).
- `source` and `target` are state ids.
- `guard` is the inferred state equality for a literal-state transition, such as `self.status == 'paid'`. A compound guard adds `and <name>` to that equality. When several routes produce the same transition, distinct additional names are sorted and joined by `or` in parentheses. A route that uses only the equality covers all the named alternatives. A transition from an enum initializer uses the branch condition as normalized by Python's `ast.unparse`.
- `file` is the path of the file the element comes from.

### Ids

The kind, a colon, then a compact JSON array of the identity parts (no spaces, non-ASCII kept):

- state: `state:[file, machine, variable, value]`
- transition: `transition:[file, trigger, source, target]`

A value holding quotes or commas is escaped inside the array, so two different states never share an id. Ids hold no line numbers, so moving code or editing comments and whitespace changes nothing. Changing an endpoint gives a REMOVED and an ADDED transition. Changing only the guard keeps the id and reports a MODIFIED transition.

### Mining rules

1. Visit functions and methods defined directly in a module or a class. Classes are recursed; functions nested in functions are not. A name defined twice keeps its last definition, as in structural.
2. Skip any function that contains `global` or `nonlocal` anywhere in it.
3. For each `if` directly in the function body or inside a `with` / `async with`, and each `elif` chained to it, read the test. An `else:` whose only statement is an `if` parses exactly as an `elif` and is read as one. Read one equality between a supported variable and a string or Boolean literal, either way round. The equality can be joined to one bare name with `and` in Python or `&&` in JavaScript and Go, in either order. A negative guard with no `else`, such as `if state != 'open': return` or `if not (state == 'open'): raise ...`, supplies that equality on the fall-through path when its body unconditionally exits. Direct exits and an `if` whose two branches exit stop scanning subsequent statements in that block; this is not general reachability analysis.
4. In the branch's body, or after a recognized exit guard, find the first assignment (`=` with one target, or annotated `x: str = ...`) to the same variable, including one inside a `with` / `async with`. Skipped on the way: any constant on a line of its own (a docstring, `...`), `pass`, a bare annotation with no value (`x: str`), an unrelated local literal assignment, and a recognizable logging statement. Rebinding `self` or a dictionary containing the tracked key stops the search. Logging is recognized by conventional names: `print`, `log`, or logging methods on `logging`, `logger`, `log`, `self.logger`, or `self.log`; arguments containing a call, assignment expression, `await`, or `yield` stop the search. These names are an observational convention, not proof that a shadowed logger is pure. Other calls and statements stop the search. An assigned string or Boolean literal supplies the target state.
5. Each match gives one transition from the guard's value to the assigned value, and the two states it joins. A state exists only as the source or target of a transition.
6. State rooted in `self` shares a class machine and gives nothing outside a class. Dictionary state rooted in a local belongs to that function; aliases between functions are not inferred.
7. After a recognized exit guard and its first literal write, carry the known value forward through explicit writes and context-manager blocks. A simple `try` with exiting handlers can contribute handler transitions and a normal continuation for a local dictionary key. The `try` body may use other literal keys of the dictionary, while accessing the tracked key or passing the dictionary itself ends tracking. A call such as `session.update(report=report, state="done")` writes a tracked literal key when every keyword value is a plain name or literal. Equivalent transitions in the same function share one edge.
8. Resolve explicitly imported Python `Enum` and `StrEnum` classes from in-scope source when their members have literal string values. Within one block, a local initialized with a known member, including through a flat tuple assignment, can supply the source of a direct `if` whose condition reads other values. A direct write to another member of the same enum supplies the target. Straight-line assignments to other locals preserve the initializer. Reassignment replaces or clears it, and the miner clears it at an unhandled statement or a block boundary. The initializer becomes a state when a transition uses it.

9. For a JavaScript module-level `const` arrow reducer with a literal default object as its first parameter, read a direct switch on the second parameter's `.type`. Each named case must return an object that spreads the current state first and then gives static fields. The final default returns the current state. For each Boolean field in the initializer, a case can preserve it or assign a Boolean literal. An unresolved write excludes that field. Assume plain data, distinct case constants, and that each dispatch feeds the previous result back to the reducer. A literal destination can be reached from the initializer, so report its edges from other reachable values. The guard identifies the action, joining alternative actions with `||` if they give the same edge.

10. For JavaScript, read a private instance method that strictly compares a private field with one entry in a module-level `const` table of frozen Symbols and assigns its single parameter to that field in the branch. The table uses `Object.freeze` and distinct literal Symbol descriptions. Resolve direct calls on `this` within the same class, including in arrow callbacks that preserve `this`. A call that passes a different entry of the same table gives one transition, named by the Symbol descriptions. The private method owns the transition. Calls with unknown arguments, optional calls, shadowed tables and callbacks with a different receiver are omitted.

11. For JavaScript, read finite class states whose immutable numeric constants are defined with `Object.defineProperty` and `indexOf` over a module-level array of distinct string labels that is neither mutated nor passed elsewhere. A constructor write identifies the field, and a getter that only returns it may be used in checks. Keep the remaining possible states across strict comparisons, branches and early returns. Exclusions can establish a single state when visible writes use only those constants. Follow bounded calls to same-file methods and helpers that receive the same instance. Arrow callbacks registered with `.on` or `.once` establish state through their own guards. A directly bound callback can run later with the state known at registration. Record an edge only when a known state reaches a different named write. Use the class machine, the field name, and the structural ID of the function or method that performs the write. This is a local, static analysis and assumes the recognized functions and getters keep their ordinary bindings.

### Left out

The miner does not see:

- `else` branches (except an `else:` holding only an `if`, see rule 3), conditions nested inside another condition or loop, and general exception handling beyond rule 7;
- compound conditions beyond rule 3, including source disjunctions, calls in the condition, and chained comparisons, plus `in`, `match`, and inequalities outside the supported exit guards and JavaScript lifecycle rules;
- computed or unresolved state values such as `make()` and enum members declared with `auto()`;
- aliases (`s = self.status`), computed keys, and attribute forms beyond direct `self.<attr>` and plain dot properties on a local JavaScript object;
- any function containing `global` or `nonlocal`;
- a lone assignment with no recognized transition: its value is no state.

## Example

```python
# src/shop/orders.py
class Order:
    def pay(self):
        if self.status == "open":
            self.status = "paid"
```

gives this `models/behavioral.json`:

```json
{
  "schema_version": 1,
  "states": [
    {
      "file": "src/shop/orders.py",
      "id": "state:[\"src/shop/orders.py\",\"shop.orders:Order\",\"self.status\",\"open\"]",
      "kind": "state",
      "machine": "shop.orders:Order",
      "value": "open",
      "variable": "self.status"
    },
    {
      "file": "src/shop/orders.py",
      "id": "state:[\"src/shop/orders.py\",\"shop.orders:Order\",\"self.status\",\"paid\"]",
      "kind": "state",
      "machine": "shop.orders:Order",
      "value": "paid",
      "variable": "self.status"
    }
  ],
  "transitions": [
    {
      "file": "src/shop/orders.py",
      "guard": "self.status == 'open'",
      "id": "transition:[\"src/shop/orders.py\",\"shop.orders:Order.pay\",\"state:[\\\"src/shop/orders.py\\\",\\\"shop.orders:Order\\\",\\\"self.status\\\",\\\"open\\\"]\",\"state:[\\\"src/shop/orders.py\\\",\\\"shop.orders:Order\\\",\\\"self.status\\\",\\\"paid\\\"]\"]",
      "kind": "transition",
      "source": "state:[\"src/shop/orders.py\",\"shop.orders:Order\",\"self.status\",\"open\"]",
      "target": "state:[\"src/shop/orders.py\",\"shop.orders:Order\",\"self.status\",\"paid\"]",
      "trigger": "shop.orders:Order.pay"
    }
  ]
}
```

Adding `elif self.status == "paid": self.status = "shipped"` to `pay` is one ADDED `state` (`shipped`) and one ADDED `transition` (`paid` to `shipped`).
