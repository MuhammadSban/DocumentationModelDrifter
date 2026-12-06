# OWN-5: Who is the first admin, and does drifter init write the admin rule and the CODEOWNERS line for /models/?

ID: OWN-5 · Date: 2026-11-26 · Supersedes: of W0-7 only the line "Not: drifter init writing a rule that owns ownership.json and scope.json"

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

init writes it, for its runner.

Option a, as it was put to the human: drifter init adds the admin rule and the CODEOWNERS line for /models/, with the email of the person running init. Every new repository is protected from its first commit.

As shown to the human, drifter init writes, in models/ownership.json, the admin list:

    { "pattern": "models/ownership.json", "owners": ["you@company.com"] }

and in .github/CODEOWNERS:

    /models/  you@company.com

Team leads still change their own rules freely. More admins are added when wanted.

On a notice from drifter check when a repository has no admin list (D3.1): No.

## Forecloses

Not: init writing the admin rule without the CODEOWNERS line.
Not: init writing neither, with the first admin entry added by hand.
Not: drifter check printing a notice when no admin rule exists; drifter doctor (build order step 4.5) may check for it.
Not: the tool changing a repository's branch settings on GitHub.

## Context

Under OWN-4 an admin list handles the changes that belong to no single rule, and a repository with no admin list has nobody to allow them, so the first admin entry cannot be checked against anything. The options were init writing the admin rule and the CODEOWNERS line for its runner, init writing the admin rule only, or neither. Detail: Phase 6 build order step 3.3, and docs/decisions/RULED/OWN-4-delegated-rule-ownership.md.
