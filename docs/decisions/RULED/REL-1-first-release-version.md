# REL-1: Which version number does the first tagged release carry?

ID: REL-1 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

1.2.0.

Option a, as it was put to the human: the next step after 1.1.0, which the hosted service already shows. The release adds the workflow and the reporter, so the number moves forward.

## Forecloses

Not: 1.1.0, 0.1.0 or 2.0.0 for the first release.
Not: pyproject.toml and GitHub_Connector/settings.py stating different versions at the tag.

## Context

pyproject.toml says 0.1.0 and GitHub_Connector/settings.py says 1.1.0, which the hosted service reports as tool_version; step 4.3 says to set one version without naming it. The options were 1.2.0, 1.1.0, 0.1.0 and 2.0.0. Detail: Phase 6 build order step 4.3; the contract does not compare tool_version (docs/contract/pod-contract.md:109).
