# TM-3: A pull request from a fork runs its own code in our CI. Is that accepted?

ID: TM-3 · Date: 2026-12-07 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Accept it. It is partly mitigated: ci.yml runs on pull_request, not pull_request_target, its token is read-only (permissions: contents: read), and the workflow uses no secret. No test holds that guard.

## Forecloses

Not: switching ci.yml to pull_request_target.
Not: giving ci.yml a secret or a token with write rights while it runs on pull requests from forks.

## Context

Threat T43 of the threat model: anyone can open a pull request from a fork, and ci.yml then runs that pull request's tests and code on a GitHub runner. The options were to require approval before a fork's workflow runs, or to accept it with the guard above. Detail: docs/diagrams/threat-model.md, row T43.
