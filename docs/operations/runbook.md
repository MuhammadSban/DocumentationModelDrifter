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

None yet.
