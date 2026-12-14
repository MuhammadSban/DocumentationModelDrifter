# Docs map

Purpose: keep a repository's architecture documentation (the three models in `/models`) in step with its code. See `base/specifications.md` §1.1–1.2.

`GLOSSARY.md` at the repository root is the glossary: the terms the spec and code use, such as drift, accepting drift and acceptance criterion.

Every file under `docs/` is listed below, with when to read it. Paths are relative to `docs/`. Keep this map current when a file is added, moved or removed.

**Which doc wins.** The authority order is in `CLAUDE.md` at the repository root.

## base/

- `base/specifications.md` — the top-level specification: purpose, requirements, acceptance criteria and the four-field answer. Read it before changing behavior, the API or the models. Q11 lists the decisions still open. Its §5 explains how this design meets the pod contract in `contract/`.
- `base/requirements-to-tests.md` — the map from REQ-01 to REQ-07 to the criteria and tests that check them, with its version line. Our tester reads it for `coverage.model`. Read it when changing a requirement, a criterion's pairs or the test list.
- `base/phase4.md` — the Phase 4 build plan: the alignment check against Team 16's package, the roadmap v1, v1.1 and v1.2 with owners and decisions D1 to D12, the contract test map, and the design questions Q1 to Q8 (decided, kept for their reasoning). A plan, not a source of truth: where it disagrees with the spec or the contract, they win.
- `base/structure.md` — the structural model's format: the generator's input, node and edge kinds, the id scheme, the verbosity levels its `verbosity` argument selects, and an example. Read it before changing the structural generator. The spec wins where they disagree.
- `base/behavioral.md` — the behavioral model's format, frozen as `generate_behavioral` writes it: state and transition kinds, the id scheme, the mining rules, what the miner leaves out, and an example. Read it before changing the behavioral generator. The spec wins where they disagree.
- `base/student-facing-spec.docx.pdf` — the course's cross-team testing rules. Read it when writing or changing tests or the tester.
- `base/overview_phase4.html` — a visual tour of the architecture as Phase 4 built it. Read it for orientation; the spec wins where they disagree.

## contract/

The pod contract with Team 16. Both teams' registry rows link it. It follows Team 16's v1.1 package with two deviations in behavior: no prose detector is required (Team 15's `issues` is always `[]`), and Team 15 adds the optional `drift`, `drift_error` and `POST /generate`. Each system lists its features in `/health`, and a tester skips, never fails, a test whose feature the target lacks. `contract/pod-contract.md` §9 lists every difference, and §10 says how it changes.

- `contract/spec-v1.1.md` — Team 16's v1.1 specification (their `SPEC.md`), copied unchanged: the prose detector, comparison rules and acceptance criteria the contract cites as "v1.1 SPEC". Its `openapi-system-v1.1.yaml` means `contract/pod-contract.openapi.yml`; the contract wins where they differ.
- `contract/pod-contract.openapi.yml` — the system API both testers call: shared routes and JSON, plus Team 15's optional additions. Read it before changing a route, a field or an error code.
- `contract/pod-contract.md` — the testing rules: sessions, fixtures, the test list T-01 to T-33 with the components and criteria each covers, the acceptance criteria, which tests skip and why, limits, retries, errors and how the contract changes. Read it when writing or changing tests or the tester.
- `contract/pod-tester.openapi.yml` — the tester API and suite report, as the course fixes them. Read it before changing the tester's routes or report.
- `contract/mapping-v1.1.yaml` — Team 16's shared classification rules, skip allowlist and code-to-doc mappings, copied unchanged. The system loads it at runtime.
- `contract/golden-outputs.json` — Team 16's expected answers for the 10 cases on their fixture repository, copied unchanged. Testers compare against it for T-01 to T-21.
- `contract/model-golden-outputs.json` — the expected answers for T-21's model version, T-22, T-23 and the drift tests T-24 to T-33, one entry per case on `kaan-kanadasi/doc-tracker-model-fixtures`. `contract/pod-contract.md` §3 describes its layout and the checklist for changing it.

## diagrams/

The models of the system; `diagrams/README.md` is their index. Each is a Markdown file whose Mermaid block is the source; GitHub draws it, and `python diagrams/render.py` renders a PNG on demand (not committed). `agents/modeling.md` has the rules for modeling and drawing.

- `diagrams/README.md` — the index of the folder: the question each model answers, how to read it, that every model there is level 6 of the authority order, and what is not there. Read it to find the model that answers your question.
- `diagrams/render.py` — renders a diagram's Mermaid block to a PNG. Run it to see a diagram outside GitHub.
- `diagrams/dependency.md` — the developer, GitHub and a tester reach one drifter core (orchestrator, GitHub integration, three generators, comparison) through the CLI, the GitHub Action (Phase 5) and the hosted service, which serves the pod contract's routes and adds change detection and a result store; the repository is only read. Below the diagram, the module map: the four layers (entry points, services, core, generators), the allowed calls, each package's public names, the five import contracts of `.importlinter` and the two imports that break the map today. Read it first to understand the system, and before adding an import between packages.
- `diagrams/data-flow.md` — the data flow of one check: the two ways in (the hosted `/system/analyze` on one kept clone per repository, the CLI on a local checkout) that meet at `drifter.check`, what is regenerated and what is only read, who writes `/models`, and what only the hosted way adds (change detection, the result store). Its table says, for each step, what sees a change to it. Read it before changing a step of a check.
- `diagrams/behavior.md` — what can happen to a request: the lifecycle of a repository under the tool (init proposes the models, a person commits them, each push is checked) with the states of one `POST /system/analyze` run inside it, and a table of every ending (aligned, drift, no verdict, the change limit, and the 400, 404 and 500 cases) with what the caller sees and whether a run file is saved. Also the same endings as the CLI's exit codes. Read it before changing an error, a status code, a limit or what is saved.
- `diagrams/models-folder.md` — the four files in `/models` and what each holds. Structural follows `base/structure.md` (imports and inherits edges, no calls); behavioral follows `base/behavioral.md` (states and transitions); init proposes one exact-path ownership rule per file.
- `diagrams/model-seam.md` — the seam between the core and the three models' generators: what each generator and schema writes, the element rule every structural and behavioral model follows, what the core does with each model in one check, how ownership is proposed and checked, and when a generator is ready to plug in. Read it before writing or changing a generator.
- `diagrams/threat-model.md` — the threat model, at level 8: scope (trust boundaries, entry and exit points, assets, trust levels), the threats T01 upward in a STRIDE matrix with the code each lives in, the countermeasures and the assessment; `diagrams/threat-model-hosted.md` and `diagrams/threat-model-cli.md` hold its closer diagrams. Read it before adding a route, a subcommand or a workflow, and before changing who may reach what.

## adr/

Architecture decision records: why a hard-to-reverse choice was made. Read them before reversing one. The folder stays here because `contract/mapping-v1.1.yaml` classifies `docs/adr/**` as DESIGN.

- `adr/0001-one-acceptance-criteria-list.md` — why AC-01 to AC-10 always carry the pod's meaning. Read it before renumbering or redefining an acceptance criterion.

## agents/

How agents work in this repository. `CLAUDE.md` at the repository root points here.

- `agents/modeling.md` — the rules for designing a model format and drawing a diagram. Read it before either.
- `agents/domain.md` — where the glossary and the ADRs are and how to use them. Read it before exploring the codebase.
- `agents/issue-tracker.md` — where specs and tickets live: an Epic under `epics/` and its Steps, with `state/WORK-ITEMS.md` as the queue. Read it before a skill publishes a spec or fetches a ticket.
- `agents/triage-labels.md` — the five triage labels and what each means. Read it before labelling an issue.

## state/

Where the work stands.

- `state/WORK-ITEMS.md` — the one queue: every Phase 5 item (W0 to W5, N1 to N6) with its tier, what it depends on, what it touches and when it is done. Read it before starting work, and trust it over memory. A plan: the spec and the contract win over it.
- `state/tracker-gaps.md` — open work: what the wired drift check still owes, and what one check still needs to become a tracker that watches a repository on its own. Each row has a fix and a check that closes it. `base/phase4.md` owns the schedule; this file owns the detail.

## operations/

What to do when the hosted service fails.

- `operations/runbook.md` — the runbook, one page: when the hosted service stops serving, roll back in Railway, what a rollback costs, and the incident notes appended after each one. Read it when `/system/health` does not answer or checks keep timing out.

## releases/

One file per tagged release.

- `releases/v1.3.0.md` — the release notes of v1.3.0, the current release: what `main` gained since v1.2.2 (Go, PHP, Ruby and Lua, more JavaScript states, and the hosted clone cache), how to upgrade, and the known limits. Read it before telling an adopter which line to add.
- `releases/v1.2.2.md` — the release notes of v1.2.2: what `main` gained since v1.2.1 on the hosted service and in the tester. Read it before telling an adopter which line to add.
- `releases/v1.2.1.md` — the release notes of v1.2.1: the workflow can be called by its tag, and what `main` gained since v1.2.0. Read it before telling an adopter which line to add.
- `releases/v1.2.0.md` — the release notes of v1.2.0, the first tagged release: how to install it, what it holds and its known limits. Read it before telling an adopter what the release does or does not promise. The root `README.md`, section "Adopt the check", holds the short adopter instructions (REL-2).

## decisions/

Calls that are not an agent's to make.

- `decisions/OPEN-DECISIONS.md` — the index of decisions awaiting the human. Read it before choosing between options; if the question has a row, stop and cite it instead of guessing.
- `decisions/RULED/README.md` — what the rulings folder holds and who may write to it: only the human. Read it before citing or looking for a ruling.
- `decisions/contract-contradictions.md` — each place where the contract, the spec, the diagrams, the course PDF or Team 16's v1.1 package disagree, with a fix, a check that closes it, and an owner. A ticket whose check passes moves to the file's closed table.

## invariants/

- `invariants/INVARIANTS.md` — what must hold, written apart from the code: each entry has an ID, its source, a grade (DEFERRED or ENFORCED-PROVEN) and its check. Read it before changing the check's answer or the ownership rules, and when an Epic lists what it relies on.

## templates/

Blank forms. Copy one into place and fill only the copy.

- `templates/README.md` — which template to copy where, who fills it, and the check that a copy is filled. Read it before starting an Epic or a design doc.
- `templates/EPIC.md` — the form for an Epic: what must change. Goal, Relies on, Steps, Done criteria, Open questions, Review.
- `templates/DESIGN.md` — the form for a design doc: the intended structure, the premises and how each was verified, and what must stay true.
- `templates/RULED.md` — the form for a ruling, word for word, with the readings it forecloses. Only the human fills it.

## epics/


Live Epics, one folder each. Finished ones move to `closed/`; never build from one.

- `epics/README.md` — how an Epic is named, how it and its W-row name each other, its branch, its lifecycle from draft to closed, and when a change needs no Epic. Read it before drafting, reviewing, building or closing an Epic.

## closed/

Finished Epics and dated records: history. Read one only when the task asks for it, and never build from it.

- `closed/E00-docs-move/EPIC.md` — the example Epic: the docs move of W2-5 (step 0.2a), written after the fact. Read it to see a filled template.
- `closed/E01-module-map/EPIC.md` — the closed Epic for W1-5 (step 0.6a): give the system's first diagram the name `diagrams/dependency.md`, extend it into the module map, and have CI check imports against it with `lint-imports`. Read it for how the module map and `.importlinter` came about; the standing model is `diagrams/dependency.md`.
- `closed/E01-module-map/DESIGN.md` — that Epic's design: the four layers, the allowed calls, the public names, the five import contracts and the two imports that break the map today.
- `closed/E02-model-parameters/EPIC.md` — the closed Epic for N7: a `verbosity` key in `scope.json` deciding how much of the code the structural model describes, from 1, the packages and their imports, to 4, every signature; `drifter init --verbosity` and `drifter update --verbosity`; and a parameters panel on the models page that previews any level. Closed with Done lines 1 and 3 not met, which its header and its Audit section record.
- `closed/E02-model-parameters/DESIGN.md` — that Epic's design: the four-level ladder, why a generation parameter lives in committed `/models`, the three generation sites the level reaches, why the panel needs no script to work, and what a complete solution would add.
- `closed/E02-system-models/EPIC.md` — the closed Epic for build order step 0.6b: add `diagrams/data-flow.md`, rename and extend `diagrams/behavior.md`, write the folder's README, review the kept models and delete the other diagram files. Read it for how the two models came about; the standing models are in `diagrams/`.
- `closed/E02-system-models/DESIGN.md` — that Epic's design: what each model holds, where the content of each deleted file went, and where the code and the build order disagreed.
- `closed/E25-models-view-cap/EPIC.md` and `DESIGN.md` — the closed Epic for W7-17 (Phase 6 build order step 7.17): the console's `/models/view` refuses a file over the check's 1 MB limit, judged from git's size before the read, and names it on the page (ruling PAGE-1). Closes T04's path 2; path 1 stays with step 7.11. Merged without a PR, by the human's decision.
- `closed/history/phase2-changes.md` — what changed from Phase 2 and v1. Read it only for course reports.
- `closed/history/deviations-review-2026-11-05.md` — the review of the former `docs/deviations/` folder, document by document: verdicts, repeats and contradictions. It was the queue's appendix; read it for why an item in `state/WORK-ITEMS.md` exists.
- `closed/history/contract-2.4.0-changes.md` — what changed from contract 2.3.0 to 2.4.0, what it means for each team's system and tester, and the matching spec changes. The contract wins where they differ.
- `closed/E08-javascript-extraction/EPIC.md` and `DESIGN.md` — the Python behavioral improvements and standalone JavaScript extraction delivered in PR #66.
## proposals/

Phase 5 proposals. Not agreed and not built, except where a file says an Epic applied part of it: nothing here changes the code, the contract or the spec until the team accepts it. Read one when its work item starts.

- `proposals/docker/docker.md` — a `.dockerignore` and a Dockerfile ordered for layer caching, both built by E06 (W1-2, W1-3), and when to split the containers (W3-6).
- `proposals/init/init.md` — which `/models` files a person may edit after `drifter init`, the self-grant hole, and `drifter validate` (W0-6, W0-7, W3-8).
- `proposals/ownership/owner-approval.md` — whether an edit by a non-owner is still a violation when an owner approved it (W0-7, W4-7).
- `proposals/language-engine/README.md` — the multi-language engine in short, and the order to read the folder in (W5-1 to W5-3). Start here.
- `proposals/language-engine/01-what-changes.md` — which parts of one check change for more languages, and which stay.
- `proposals/language-engine/02-language-adapters.md` — per-language adapters. Superseded in part by 04.
- `proposals/language-engine/03-language-mapping.md` — what each language becomes in `structural.json`.
- `proposals/language-engine/04-one-template.md` — the design: one engine, and one table row plus one query file per language.
- `proposals/language-engine/05-decisions-log.md` — the decisions D1 to D11, the questions O1 to O5 (ruled 2026-12-06, in `decisions/RULED/`) and what was only suggested.
- `proposals/language-engine/06-init.md` — how `drifter init` changes beyond Python.
- `proposals/language-engine/final_templates.md` — the end state after steps a to d, and its seams.
- `proposals/language-engine/research-multi-language.md` — the options for reading more languages, measured.
- `proposals/language-engine/research-template-engine.md` — how to build the engine, ranked by CPU time, memory and effort.
- `proposals/language-engine/guide.html` — a visual guide to the folder.

## research/

Background: outside evidence and reviews. Read it for the reasoning behind a work item; never build from it. `state/WORK-ITEMS.md` replaces the to-do lists inside these files.

- `research/research-evidence.md` — Team 15's tool research, as a table: what runs at runtime, what only serves tests, what is rejected. Team 15's choices, not the pod contract.
- `research/javascript_behavioral_coverage.py` — measures found, missed and extra transitions in three hand-labeled JavaScript workflows at pinned commits. Run `python docs/research/javascript_behavioral_coverage.py` after installing Drifter from this checkout.
- `research/mage-engineering-env.md` — lecture notes on how MAGE sets up an engineering environment for agents; §14 is the research behind them, with its sources.
- `research/mage_take.md` — a review of this project against MAGE.
- `research/mage-alignment.html` — a visual explainer of MAGE's alignment checks.
- `research/industry-architecture-research.md` — how other drift tools are built, and what that means here.
- `research/architecture-review.html` — a review of the model and drifter code, findings A to F (the Wave 3 refactors).
- `research/language-engine-prototype/` — the rebuilt prototype of the language engine, with its own README: the engine, a query file for Python and each of the seven languages, and the comparison behind decision D1 of `proposals/language-engine/05-decisions-log.md`, which anyone can rerun. Research code with its own `requirements.txt`; nothing in drifter reads it.

## reports/

Evidence kept with a course report. A record of what was observed on the dates it names: read it to check a claim of the report; never build from it, and do not edit a file after the report is submitted.

- `reports/phase6/evidence/history.md` — the fuller text of the Phase 6 report's answers before they were cut to length: earlier commits and tags, every pull request after `v1.2.0`, earlier run counts, first-attempt failures and their fixes, and what was or was not repeated on the final commit.
- `reports/phase6/evidence/language-rollout-follow-up.md` — Barshan's language and behavioral model work through E33, REQ-02 verification and the behavioral coverage check on our own code.
- `reports/phase6/evidence/t15-suite-vs-t15-system.json`, `t15-suite-vs-t16-system.json`, `t16-suite-vs-t15-system.json`, `t16-suite-vs-t16-system.json` — the four suite reports of the cross-team runs on the tag `v1.2.2` (`5c34ac3`), as each team's deployed tester returned them.
- `reports/phase6/evidence/a858594/`, `5eff222/`, `7a4113b/` — the same four reports from the runs on those earlier commits.
- `reports/phase6/evidence/b46b7a6/`, `37a2f58/` — our suite's report against our own system on those two commits of `main` past the tag; `37a2f58/limit-checks-L10-L13.json` holds the two limit checks repeated on the live service on 2026-12-10.
- `reports/phase6/evidence/83b82fe/` — the evidence for the tag `v1.3.0` (`83b82fe`): the four suite reports of the cross-team runs on 2026-12-12, the two limit checks repeated on the live service (`limit-checks-L10-L13.json`), and the mypy and pyright output on that commit (`mypy-83b82fe.txt`, `pyright-83b82fe.txt`).
- [`reports/phase6/evidence/7701526/`](reports/phase6/evidence/7701526/README.md) — the local Windows pytest results and dependency audit for `v1.3.1` (`7701526`) on 2026-12-13.
- `reports/phase6/evidence/mypy-a858594.txt`, `mypy-5eff222.txt`, `mypy-7a4113b.txt`, `mypy-5c34ac3.txt`, `mypy-triage-7a4113b.txt`, `pyright-triage-5c34ac3.txt` — the output of the type checks run by hand on those commits, and the triage of their findings.
