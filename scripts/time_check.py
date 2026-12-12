# times whole hosted checks, so a performance change has a before number and an after number taken the same
# way (Epic E06, steps 1 and 5). Writes run files into a temporary folder and nothing else; needs no Railway.
# Usage: python scripts/time_check.py --repo OWNER/NAME --commit REF --runs 3

import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "Source"
sys.path.insert(0, str(SOURCE))

from GitHub_Connector import analysis  # noqa: E402
from GitHub_Connector.schemas import AnalysisRequest  # noqa: E402
from GitHub_Connector.settings import get_settings  # noqa: E402

# matches what analyze() accepts before any git work, so a ref is resolved to a full SHA first
HEX = "0123456789abcdef"


def resolved(repo: str, ref: str) -> str:
    # turns any ref into the 40-character SHA analyze() requires, asking the remote when it has to
    if len(ref) == 40 and all(c in HEX for c in ref.lower()):
        return ref.lower()
    url = get_settings().remote_base_url.rstrip("/") + "/" + repo + ".git"
    out = subprocess.run(["git", "ls-remote", url, ref], capture_output=True, text=True, check=True).stdout
    if not out.strip():
        raise SystemExit(f"{ref} is not a ref of {repo}")
    return out.split()[0]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="drifter-timing-") as runs:
        get_settings.cache_clear()
        get_settings().runs_dir = Path(runs)
        commit = resolved(args.repo, args.commit)
        print(f"repo: {args.repo}  commit: {commit}  runs: {args.runs}")
        for n in range(1, args.runs + 1):
            start = time.monotonic()
            try:
                result = analysis.analyze(AnalysisRequest(repository=args.repo, commit_id=commit))
                ending = result.status.value if hasattr(result.status, "value") else str(result.status)
            except Exception as err:  # a failed run is still a timing, so it is reported, not raised
                ending = f"{type(err).__name__}"
            print(f"run {n}: {time.monotonic() - start:.2f}s  ({ending})")


if __name__ == "__main__":
    main()
