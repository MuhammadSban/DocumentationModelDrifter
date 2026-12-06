# O4: what a behavioral model needs from a parse

Question: what does today's Python behavioral model read from a syntax tree, which of those facts can a query file give for TypeScript, and what is missing?

Nothing here was prototyped or measured (the brief of Epic E15: "no engine work"). It is a reading of `Source/models/behavioral_model.py` at `origin/main` on 2026-12-06 against the engine of this folder and the grammar `tree-sitter-typescript` 0.23.2.

## What the Python model needs

`generate_behavioral` finds a transition where a function checks a variable against a string and then assigns another string to the same variable. It needs seven kinds of fact:

| # | Fact | Where the code reads it |
|---|---|---|
| 1 | Each function and method with its id, keep-last on a duplicate name, and its class: the same elements as the structural model | `_collect` |
| 2 | Whether the function holds `global` or `nonlocal` anywhere; such a function is skipped | `_collect` |
| 3 | The statements of a body **in order**, and for each one its kind: an exit (`return`, `raise`, `break`, `continue`), a `with` block, an `if` with its `elif` chain and its `else`, an assignment, anything else | `_scan`, `_exits`, `_conditional` |
| 4 | The test of an `if` as one of two shapes: `variable == "text"`, or, for an exit guard, `variable != "text"` and `not variable == "text"`. Any other test is no guard | `_guard` |
| 5 | The variable as a local name, `self.attr`, or either with a literal string key (`order["state"]`) | `_variable` |
| 6 | In the guarded body, the **first** assignment of a string to that variable, reached only through statements known to be harmless: `pass`, a docstring, a logging call whose arguments call nothing, an assignment of a literal to another local. Any other statement before it ends the search | `_destination`, `_logging` |
| 7 | For an exit guard, the statements **after** the `if`, which are the guarded body | `_scan` |

Facts 1, 4 and 5 are local shapes. Facts 2, 3, 6 and 7 are about order and about every other statement in the body.

## What a query file can give for TypeScript

The engine turns the matches of one query into facts by nesting byte ranges. That gives local shapes well and order only by position.

| Fact | TypeScript syntax | From a query file? |
|---|---|---|
| 1 Functions, methods, classes | `function_declaration`, `method_definition`, `class_declaration` | Yes: `typescript.scm` reads them today. Arrow functions bound to a name are not read |
| 4 The guard | `binary_expression` with `===` or `==` and a `string`; `!==`, `!=` and `!(…)` for the exit guard | Yes, with the four names of 04 (`@guard.variable`, `@guard.value`) and one more to tell `==` from `!=`. A predicate (`#match?`) can pick the operator |
| 5 The variable | `identifier`, `member_expression` on `this`, `subscript_expression` with a `string` | Yes, as text. `this.state` stands where Python has `self.state` |
| 6 An assignment of a string | `assignment_expression` inside an `expression_statement`; `lexical_declaration` for a local | The assignment itself, yes (`@assign.variable`, `@assign.value`). That it is the **first** statement that matters, no |
| 2 `global`, `nonlocal` | TypeScript has neither. A function can assign to any outer variable without saying so | Not needed, but the rule it stands for (the variable belongs to this function) has no syntax to read |
| 3 Statement kinds in order | `return_statement`, `throw_statement`, `break_statement`, `continue_statement`, `if_statement` with `else_clause` | Each kind can be captured. The order, and "every statement that is not one of these", cannot be said in the vocabulary of 04 |
| 7 The statements after an exit guard | The siblings after the `if_statement` in a `statement_block` | No: a query matches nodes, not "the rest of the block" |

## What is missing

- **A statement-level vocabulary.** The four names of 04 (limit 4) say that a guard and an assignment exist. Today's model also depends on what stands between them and after them. The engine would need captures for a block, for each statement kind and for "any other statement", and one rule, written once, that walks a block in order. That is a second small engine beside the nesting rule, not four more names.
- **`switch`.** TypeScript code that moves between named states usually writes `switch (state) { case "open": … }`. The Python model reads only `if` and `elif`, so a model that copies it would miss the common form. `case` adds fall-through, which Python's `match` does not have.
- **States that are not strings.** The Python model leaves out Enum members on purpose. In TypeScript, states are more often an `enum` member or a member of a union type than a bare string; a union of string literals is read, an `enum` is not.
- **Logging and harmless statements.** Fact 6 knows Python's `logging` and `print`. TypeScript needs its own list (`console.log`, a logger object), which is data per language that the row of `languages.toml` does not have yet.
- **`with`.** TypeScript has no context manager; `try` and `finally` take its place, and the Python rule that a `with` may swallow a `raise` has no counterpart to copy.

## What it means for O4

- A behavioral model for TypeScript that gives the same answers as Python's needs the statement-level vocabulary first. Step d of 04 (Python behavioral on the template, byte-identical) needs the same vocabulary, so it is built once, for Python, and TypeScript is its second user.
- A smaller model, "a guard and an assignment in its body", can be built from the four names of 04. It would not be the Python model: it misses exit guards, and it accepts assignments the Python model refuses.
- Row N2 of `docs/decisions/OPEN-DECISIONS.md` says the Python miner finds 0 states on this repository. Whether the model is worth carrying to more languages depends on that row, which is open.
