# holds v1 runtime settings

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# anchors defaults to the repo, the app runs from Source/ so CWD cannot be trusted
REPO_ROOT = Path(__file__).resolve().parents[2]
VERSION = "1.1.0"


def build_label() -> str:
    # adds the deploy's short commit, so a run says which build produced it (decision T12-Q5)
    sha = os.environ.get("RAILWAY_GIT_COMMIT_SHA", "")
    return f"{VERSION}+{sha[:7]}" if sha else VERSION


class AnalysisSettings(BaseSettings):
    # reads DRIFTER_* variables, ignores everything else in the environment
    model_config = SettingsConfigDict(env_prefix="DRIFTER_", extra="ignore")

    # resolves owner/name to <base><owner>/<name>.git, tests point it at local bare repos
    remote_base_url: str = "https://github.com/"

    # stores run files when no Railway volume is attached, wiped on redeploy and restart
    runs_dir: Path = REPO_ROOT / "runs"

    # holds the kept clone cache, one folder per repository (Epic E06); None means a fixed folder in
    # the system temp dir, so the cache is the container's own disk and is lost on every redeploy
    clone_dir: Path | None = None

    # points at the pod's shared mapping, loaded at runtime (contract section 1)
    mapping_file: Path = REPO_ROOT / "docs" / "contract" / "mapping-v1.1.yaml"

    # caps each git call and the whole analysis, both end in 500 ANALYSIS_FAILED; 80 s stays under the pod's 90 s per call (spec 2.2)
    git_timeout: float = 60
    analysis_deadline: float = 80

    # runs at most this many analyses at once, extra requests wait for a slot
    max_concurrent: int = 2


@lru_cache
def get_settings() -> AnalysisSettings:
    # caches the settings, tests clear the cache after repointing the environment; a Railway
    # volume, when attached, holds the run files so they survive a redeploy (D6)
    settings = AnalysisSettings()
    volume = _volume()
    if volume is not None:
        settings.runs_dir = volume
    return settings


def _volume() -> Path | None:
    # returns the Railway volume's mount path, which Railway sets when one is attached
    path = os.environ.get("RAILWAY_VOLUME_MOUNT_PATH")
    return Path(path) if path else None


def storage() -> str:
    # names where run files land, for /health: volume survives a redeploy, ephemeral does not
    return "ephemeral" if _volume() is None else "volume"


def require_volume_on_railway() -> None:
    # refuses to start on Railway without a volume, so saved results are never silently lost (D6)
    if os.environ.get("RAILWAY_PROJECT_ID") and _volume() is None:
        raise RuntimeError("on Railway the run store needs a volume; attach one to this service")
