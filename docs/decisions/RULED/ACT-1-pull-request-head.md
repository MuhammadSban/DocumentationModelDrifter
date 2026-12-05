# ACT-1: On a pull request, which commit does drifter.yml check as the head?

ID: ACT-1 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Their last commit.

Option a, as it was put to the human: the pull request's last commit. A permanent commit. The saved answer names something anyone can check again later with the CLI or the hosted service. Drift that only appears after merging is caught by the check on main after the merge.

## Forecloses

Not: checking the temporary merge commit GitHub checks out by default on pull_request.
Not: a saved answer that names a commit GitHub does not keep.

## Context

On pull_request GitHub checks out a temporary commit that merges the branch into the target branch, and the card of step 4.2 said to name both ends without choosing the head. The options were the pull request's last commit or GitHub's merge commit. Detail: Phase 6 build order step 4.2.
