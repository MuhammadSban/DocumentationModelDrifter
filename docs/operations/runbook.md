# Runbook: the hosted service stops serving

One page for the person on call. Build order step 7.15, cut down (W7-15).

## When

The hosted service on Railway stops serving. Either:

- `GET /system/health` does not answer, or
- checks keep timing out while health answers.

## Do

1. In Railway, open the service's **Deployments** tab, find the previous successful deployment, click the three dots at its end, choose **Rollback** and confirm.
2. Record three things:
   - the time the service stopped,
   - the time `GET /system/health` answered again,
   - if one repository's content caused it, that repository and commit. It will recur on the next check of that commit.

## Know

- **A rollback restarts the container.** In-memory course sessions are cleared, in-flight requests are lost, and the service stops for a moment.
- **A rollback restores that deployment's image and variables, with no rebuild.** The next push to `main` deploys the newest code again, so fix or revert the cause in git first if the code caused it.
- **A rollback is not zero-downtime.** The old container stops before the new one answers: expect 4 to 9 s down per switch (the dry run of 2026-12-09, under Incidents).
- **After a rollback, health cannot tell which build is live.** `tool_version` answers `1.1.0` with no `+sha`. Finish with a **Redeploy** of the intended deployment, which restores the sha, or check the ACTIVE row in **Deployments**.
- **A deliberate flood comes back after the restart.** That is an accepted risk: threats T07 and T10 of `../diagrams/threat-model.md`; step 7.12, which would have capped a caller, is dropped.
- **Never touch the service during a grading window unless it is down.**

## Afterwards

Append an incident note of five lines to this page, under Incidents:

```
### <date>: <what stopped>
- Stopped: <time>
- Answered again: <time>
- Cause: <what, with the repository and commit if content caused it>
- Fix: <what was done>
```

## Incidents

Times in an entry are local with the zone named. An outage is counted from the last health answer to the first one after it.

### 2026-12-09: a dry run, nothing stopped (outside any grading window)
- Stopped: 12:34:04 EST (17:34:04 UTC), the last answer before the rollback from `32350da` to `21839c1`; then 12:35:15 for the rollback back to `32350da`, and 12:36:35 for a redeploy of `32350da`.
- Answered again: 12:34:13, 12:35:20 and 12:36:44 EST: about 8 s, 4 s and 8 s down, at most 9 s, 5 s and 9 s (a 1-second poll of `/system/health` with a 3 s timeout, so each is resolved to about 4 s).
- Cause: deliberate, to measure the time to recover. No repository's content was involved.
- Fix: none needed. After each rollback health answered `1.1.0`; after the redeploy it answered `1.1.0+32350da`.
