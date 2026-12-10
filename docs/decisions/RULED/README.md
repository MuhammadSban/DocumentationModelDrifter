# Rulings

The human's rulings, word for word, one file each: `<id>-<slug>.md`, copied from `docs/templates/RULED.md`.

- Each ruling is the human's, word for word. The human writes it, or an agent drafts it and the human approves the exact text at the permission prompt (.claude/settings.json asks before any write here). Agents never write here without that approval
- Agents open a ruling with the Read tool, cite it by its ID, and act on it as written. They do not ask the question again or decide it differently.
- A ruling is never edited to change its meaning. A new ruling supersedes it and names it in `Supersedes:`.
- An answered row leaves `docs/decisions/OPEN-DECISIONS.md` in the same commit that files its ruling here.

| ID | Ruling | File |
|---|---|---|
| W0-7 | S1 + S4; scope.json per key (D8.2 = a, D8.3 = b) | W0-7-self-grant-hole.md 
| OWN-1 | A broken ownership.json at the base gives no verdict, INVALID_MODELS | OWN-1-broken-base-ownership.md |
| OWN-2 | A root commit is judged with its own ownership.json | OWN-2-root-commit-own-rules.md |
| OWN-3 | INV-2 keeps its full promise; a hand-added rule owning the two rule files closes the two-push case, before the tag | OWN-3-inv-2-full-promise.md |
| OWN-4 | Delegated ownership of the rules, before the tag: a rule's owners may change its owners, an admin list handles the rest. Supersedes OWN-3 in part and one line of W0-7 | OWN-4-delegated-rule-ownership.md |
| OWN-5 | drifter init writes the admin rule and the CODEOWNERS line for /models/, for the person who runs it; no notice from drifter check. Supersedes one line of W0-7 | OWN-5-init-writes-admin-rule.md |
| ACT-1 | On a pull request drifter.yml checks the pull request's last commit, not GitHub's merge commit | ACT-1-pull-request-head.md |
| ACT-2 | A new branch is judged from its split point; a base that cannot be fetched gives no verdict | ACT-2-no-usable-base.md |
| ACT-3 | The advisory input of drifter.yml is on by default | ACT-3-advisory-by-default.md |
| REL-1 | The first tagged release is 1.2.0 | REL-1-first-release-version.md |
| REL-2 | A short "how to adopt" section ships with the first tag; the full adopter docs follow it | REL-2-adopt-section-with-the-tag.md |
| INIT-1 | drifter init writes the adopter's caller workflow by default, in the release after the first tag | INIT-1-init-writes-the-workflow.md |
| INIT-2 | drifter doctor is a separate, later step | INIT-2-doctor-is-a-later-step.md |
| D7.4 | A forgeable author email is accepted and documented; S4 is the authority | D7.4-author-email-is-accepted.md |
| PAGE-1 | The models page is still drawn when a file is broken, with a visible error naming it | PAGE-1-models-page-shows-the-error.md |
| PAGE-2 | The models page's chip says "changed since previous commit"; never "drift" for two commits | PAGE-2-chip-wording.md |
| REF-1 | W3-4 is cut to its minimal version; the list of model kinds waits for a third generated kind | REF-1-w3-4-minimal-version.md |
| REF-2 | Build order steps 2.1 and 2.2 run after the tag; 2.3 at any time | REF-2-refactors-after-the-tag.md |
| VAL-1 | drifter validate reads the files in /models as they are on disk | VAL-1-validate-reads-the-disk.md |
| VAL-2 | drifter validate fails exactly when drifter check would refuse the files; everything else is a warning | VAL-2-validate-warns-on-an-odd-email.md |
| SCOPE-1 | scope.json gets no schema_version; the spec line is narrowed | SCOPE-1-scope-json-has-no-schema-version.md |
| REF-3 | Build order step 1.1 runs before 3.2; step 1.2 after the tag | REF-3-group-1-order.md |
| OWN-6 | Anyone may add a rule after all the others; any other change to the rule list needs a rules admin | OWN-6-anyone-may-append-a-rule.md |
| OWN-7 | A change hidden in a merge beside an allowed author's change passes the check and is left to S4; INV-2 names the limit | OWN-7-evil-merge-is-s4s.md |
| CON-1 | Epic E12's two contract wording gaps are Team 15 deviations now; the contract is amended with Team 16 later | CON-1-e12-contract-wording-is-a-deviation.md |
| D6 | Elixir, Haskell, Julia and Zig are out of the language plan | D6-four-languages-are-out.md |
| LANG-1 | The language engine adds seven languages: Go, PHP, Ruby, Lua, TypeScript, Scala, Rust. Supersedes D4 of 05-decisions-log.md | LANG-1-seven-languages.md |
| LANG-2 | W5-1 and step 6.2 run before the tag; W5-2 and W5-3 go to Barshan after it | LANG-2-research-before-the-tag.md |
| O1 | Duplicate ids: the trait, parameter types, a marker for a Scala object and a Ruby class method, a counter for Go's init, then keep-last | O1-duplicate-ids.md |
| O2 | The answer gains no "partly read" list; all seven languages are fail rows; M1 also leaves out Go's _test.go files | O2-no-partly-read-list.md |
| O3 | Go ships without import edges; a package node kind follows as its own step | O3-go-import-edges.md |
| O4 | The seven languages inherit the behavioral model once Barshan fixes it for Python and JavaScript | O4-behavioral-models-are-inherited.md |
| O5 | Python's edges are resolved through bindings, as today; step c waits on three comparisons | O5-python-edges-through-bindings.md |
| VOL-1 | aligned is strict, as contract 2.5.0 says; volatility decides within_tolerance, shown only by drifter check and drifter report; no contract change | VOL-1-aligned-is-strict.md |
| VOL-2 | E16 rewords one sentence of INV-2: raising volatility lets changes through with within_tolerance true, aligned stays false | VOL-2-inv-2-names-within-tolerance.md |
| D7.1 | Slot hogging (T07) and the tester as a sender (T13) are accepted for now; the per-client cap is decided after the tag in a ruling that supersedes this one | D7.1-slot-hogging-is-accepted-for-now.md |
| D7.2 | One course session without a credential is accepted (T08, T39); no contract change | D7.2-one-course-session-without-a-credential-is-accepted.md |
| D7.5 | Mermaid from a CDN and the Google Fonts stylesheet are accepted for now (T25) | D7.5-third-party-script-and-fonts-are-accepted-for-now.md |
| D7.8 | A full volume is accepted with a storage alert (T35); nothing is deleted and no cap is planned | D7.8-a-full-volume-is-accepted-with-a-storage-alert.md |
| TM-1 | course.py's two session maps are not capped (T09); a restart is the recovery | TM-1-course-session-maps-are-not-capped.md |
| TM-2 | A level message from any window is accepted (T26) | TM-2-level-messages-from-any-window-are-accepted.md |
| TM-3 | A fork's pull request running in CI is accepted (T43); ci.yml stays on pull_request with a read-only token | TM-3-fork-pull-requests-run-in-ci.md |
| CLI-1 | In drifter check, init and update every error that is not a drift_error prints one line to stderr, nothing to stdout, and exits 2 (step 7.8: T32, the CLI's part of T05); init's refusals keep exit 1; no contract change | CLI-1-a-crash-exits-2.md |
| E19-a | INVARIANTS.md gains INV-4, no outside input reaches a backtracking regex, at DEFERRED; a scratch-branch CI run on the human's word promotes it | E19-a-inv-4-at-deferred.md |
| E19-b | A scope.json or ownership.json pattern is at most 4096 characters, else INVALID_MODELS; worst cases at the limit each under 1 s of CPU, so the matcher is the bit-row design | E19-b-pattern-limit-4096.md |
| E19-c | T31's threat row drops the attack's exact inputs and points to tests/drifter/test_glob_cost.py; the measured times stay | E19-c-t31-inputs-in-the-test-only.md |
| E19-d | An ordinary check stays under 1 s of CPU on fixed inputs (default_scope() with JavaScript, 200 literal rules, 5,000 paths); literal patterns match by string equality | E19-d-ordinary-check-under-1s.md |
| E24-a | When drifter.yml cannot get a base, the run keeps an empty answer file: no verdict, exit 2, the reason in the log and the job summary | E24-a-no-base-keeps-an-empty-answer-file.md |
| E24-b | A push that creates the default branch: a root commit head gets no --base (OWN-2); otherwise the base is the head's root commit | E24-b-base-for-a-first-push.md |
| T6-1 | The tester follows contract section 6 in full at its run limit: stop at 570 s, read the system's report, answer 500; a small change, no contract edit | T6-1-tester-follows-section-6-at-its-run-limit.md |
