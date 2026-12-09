# E22-a: Which psf/requests release does the E22 load test pin?

ID: E22-a · Date: 2026-12-08 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

v2.34.2: the latest release, pinned by SHA (`6e83187b8feb273ed4c6cdab5efd8d54901dfab3`). This matches what Q15 was for: the newest release at a fixed commit.

## Forecloses

Not: the latest 2.32.x, as grilling Q15 was literally worded.
Not: an unpinned tag or a branch.

## Context

In the E22 grilling (Q15) the human accepted "the latest 2.32.x", on the drafter's belief that 2.32.x was the latest line; the design review at `01ca519` found the latest release is `v2.34.2` and opened row E22-a. The options were the latest 2.32.x or `v2.34.2`. Detail: `docs/epics/E22-load-test-baseline/EPIC.md`, Open questions.
