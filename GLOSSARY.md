# Model drift

Keeps a repository's architecture models in step with its code, as Team 15's system in the Pod 15/16 contract.

## Language

**Models**:
The files in `/models` that describe the code's structure, behavior and ownership; this system's documentation.
_Avoid_: docs, diagrams

**Drift**:
A difference between what the code is and what the models say it is.
_Avoid_: issue, finding (those are the pod's prose findings)

**Element**:
One thing the structural or behavioral model describes, such as a class, an import or a transition, known by an id that stays the same while the thing does.
_Avoid_: node (one structural kind), entry

**Accepting drift**:
A person committing updated models after a false verdict; the git history of `/models` records who and when.
_Avoid_: approving, review decision (the pod's Phase 5 mechanism for the same thing)

**Acceptance criterion**:
One of the pod's checks AC-01 to AC-10, with the pod's meaning; this system says how it meets each one. AC-11 is this system's own and counts as AC-02.
_Avoid_: Team 15 AC (there is only one list)

**Model parameter**:
A key of a repository's committed `scope.json` other than `include` and `exclude`: either a generation parameter or a check parameter. `PARAMETERS` in `Source/drifter/check.py` declares every one.
_Avoid_: setting, option, config (those suggest something a reader or a deployment chooses)

**Generation parameter**:
A model parameter that changes what a generator emits, rather than which files it reads. Verbosity is the only one. Volatility is a check parameter, not one of these. Being in `/models`, the committed value is part of what INV-1 fixes the bytes on, so a check never takes it from a request or a browser. The models page and the console may preview another value, which changes nothing in the repository.
_Avoid_: setting, option, config (those suggest something a reader or a deployment chooses)

**Check parameter**:
A model parameter that changes how the check judges the differences it finds, never which differences it finds or what a generator emits. Volatility is the only one. The check reads it from committed `/models` at the base and at the head of the range being judged, and the stricter of the two decides; a preview on the models page changes nothing in the repository.
_Avoid_: threshold, sensitivity

**Verbosity**:
The generation parameter that says how much of the code the structural model describes, as a level from 1 to 4: Overview, Types, Members, Full. The ladder is in `docs/diagrams/models-folder.md`.
_Avoid_: detail, grain (grain is row N3's open question of what an element is at all), size

**Volatility**:
The check parameter that says how many changed elements one model may carry and stay within tolerance, as a level from 1 to 4: Exact, Light, Moderate, Loose, tolerating 0, 3, 9 and 29. Absent means 1. It never decides `aligned` (VOL-1). Every difference is listed at every level, and an ownership violation is never tolerated. The levels are in `docs/diagrams/models-folder.md`.
_Avoid_: tolerance (the number a level allows, not the parameter), strictness

**Within tolerance**:
The value `drifter check` prints beside the contract's four fields, `within_tolerance`: true when no model carries more changed elements than `scope.json`'s volatility tolerates and no ownership rule is broken. It gives the CLI and `drifter report` their exit code. `aligned` true implies it; at volatility 1 the two are equal. It is never in `/analyze` (VOL-1).
_Avoid_: aligned (the contract's fact, false whenever anything is listed), tolerated verdict

**Level**:
One rung of the verbosity ladder, or one of the four volatility levels; say "volatility level" for the second. Say which of the two a sentence means: the **committed level**, in `scope.json`, which every check and `drifter update` use, or the **previewed level**, which the models page's parameters panel or the console's sliders are drawing for one reader and which changes nothing in the repository.
_Avoid_: verbosity (the parameter, not one of its values), mode

**Rules admin**:
An owner, in the ownership rules at the base, of the admin rule: the first rule whose pattern is exactly `models/ownership.json`. Only a rules admin may remove, insert, move or rewrite a rule; a rule's own owners may change that rule's owners, and anyone may add a rule after all the others.
_Avoid_: admin list, gatekeeper, owner of ownership.json (a broader rule such as `models/**` does not make one)

### Threat model

**Trust level**:
A set of rights the tool gives to parties it cannot tell apart further, such as an anonymous caller or a rules admin.
_Avoid_: role, privilege, permission

**Entry point**:
One place where a request or data from outside comes into the tool: a route with its method, a `drifter` subcommand, or a workflow file. The module map's layer 1 names the modules that hold them.
_Avoid_: endpoint, interface, attack surface (the sum of them)

**Exit point**:
One place where the tool hands data to something outside itself: a response, a file it writes, a log line, an outbound call.
_Avoid_: output, sink

**Asset**:
Something an attacker wants to take, change or stop, such as the verdict or a check slot.
_Avoid_: resource, target

**Trust boundary**:
A line that a request or data crosses from a less trusted party to a more trusted one.
_Avoid_: seam (where a module's interface lives), perimeter

**T-id**:
The stable number of one threat, T01 upward; never reused, even after the threat is fixed.
_Avoid_: threat number, risk id

**Flood**:
Sustained demand above what the hosted service can finish, so that callers time out who would otherwise have been served. Observable as checks arriving faster than the measured ceiling for more than a minute while most answers are 500 `ANALYSIS_FAILED` timeouts, or as the sync routes no longer answering while `/system/health` stays up. The ceiling is the number step 5.2 measures; until then it is about 2.7 checks per second with 2 slots, from the load page. A short burst that clears by itself is not a flood, and neither is a crash or freeze caused by repository content (T04, T31).
