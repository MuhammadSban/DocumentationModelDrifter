# DocumentationModelDrifter

Keeps a repository's architecture models (`/models`) in step with its code. `docs/README.md` maps every doc.

## Adopt the check

Version 1.2.2, tag `v1.2.2`. The full adopter docs follow the tag; `docs/releases/v1.2.2.md` holds the release notes. Do not call the workflow at `v1.2.0`: at that tag its own-commit check fails for an annotated tag.

1. Install the tool and commit `/models`: `pip install git+https://github.com/MuhammadSban/DocumentationModelDrifter@v1.2.2`, then `drifter init` in your repository.
2. Add one workflow file, for example `.github/workflows/drifter.yml`:

   ```yaml
   name: drifter
   on: [push, pull_request]
   permissions:
     contents: read
   jobs:
     drifter:
       uses: MuhammadSban/DocumentationModelDrifter/.github/workflows/drifter.yml@v1.2.2
   ```

3. Drift only warns until you set `advisory: false` under `with:` on that job. A check that could not run is red either way.
4. To make the check required, add `drifter / drifter` to the required status checks of your default branch, in a branch protection rule or a ruleset.

Three warnings:

- **An author email is a claim, not proof.** Anyone can set `user.email` to an owner's address, and the ownership check accepts the commit. For who really made a change, rely on GitHub review: CODEOWNERS with required review.
- **Always give the base.** The workflow does. By hand, run `drifter check <head> --base <base>`; on the hosted service, send `base_commit`. Without a base the check compares with the first parent only, so in a push of two commits the first can loosen a rule and the second can use it unseen.
- **Protect the caller workflow file.** A pull request can edit it so drifter never runs while a job of the same name still passes. Put the file under CODEOWNERS with required review.

## Deployed

- **URL:** https://documentationmodeldrifter-production.up.railway.app (console at `/`, tester at `/tester`, API under `/system`, health at `/system/health`)
- **Railway:** project `graceful-creativity`, service `DocumentationModelDrifter`, environment `production`
- **Deploys:** automatically on every push to `main`; `/system/health`'s `tool_version` names the deployed commit
- **Settings:** set in the Railway dashboard: Dockerfile builder, health check on `/system/health` with a 300 s timeout, restart on failure with at most 3 retries
- **Saved results:** on a Railway volume attached to the service, so they survive a redeploy; `/system/health` says `storage: volume`. Without a volume the app refuses to start on Railway

The `DocumentationDrifter` service in the same project deploys the separate repository `MuhammadSban/DocumentationDrifter`. It is a different deployment; leave it as it is.
