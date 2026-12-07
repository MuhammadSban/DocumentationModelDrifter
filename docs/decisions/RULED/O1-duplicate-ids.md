# O1: How are duplicate ids resolved in the language engine?

ID: O1 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

The engine resolves a duplicate id in this order, the same for every language. A method of a Rust trait impl carries the trait, with its type arguments, in its id. A name defined more than once in one scope carries its parameter types, in the languages whose query file captures them. A Scala object that shares its name with a class or trait carries a `$` after its name. A Ruby class method carries a marker that an instance method does not. The second and later `func init()` of a Go file carry a counter. Whatever still collides keeps its last definition, as Python does today.

A name defined once keeps its plain id. Python ids do not change.

## Forecloses

Not: `INVALID_MODELS` because two definitions of one file share an id.
Not: keep-last as the first or only rule.
Not: a change to any id that Python has today.

## Context

Row O1 proposed three rules. Measured on 29 repositories (Epic E15), they leave 1,412 of 2,350 duplicate ids, 1,036 of them a Scala class beside its companion object, and keep-last drops 133 Ruby elements that exist at runtime. Detail: docs/research/language-engine-prototype/DECISIONS-BRIEF.md and RESULTS.md.
