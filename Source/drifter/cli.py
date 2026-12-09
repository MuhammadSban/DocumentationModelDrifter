# runs the drifter command line on a local checkout, the current folder by default. check prints the
# contract's four fields and within_tolerance, canonical JSON, and exits 0 within tolerance, 1 on
# drift, 2 with no verdict.
# init writes the four /models files from a commit and refuses (exit 1) to overwrite one unless
# --force; it names the person who runs it, by their git email, as the first rules admin in
# ownership.json and as the owner of /models/ in CODEOWNERS (OWN-5). --verbosity sets how much of
# the code the structural model describes, before the first model is generated, and is written
# into scope.json where it is not the default. update rewrites
# structural.json and behavioral.json from the scope committed at the commit, leaving
# ownership.json alone; it writes scope.json only when its own --verbosity gives a new level, which
# regenerates at that level and makes it the baseline in one commit. A no-verdict code prints its
# drift_error and exits 2 for every command; any other error in check, init or update, a failed git
# call included, prints one line to stderr naming it and exits 2, so a crash never reads as drift
# (CLI-1). report reads a saved answer of check and writes GitHub
# annotations and a job summary; it exits with the answer's own code, or 0 on drift with --advisory.
# init and update write nothing, and exit 1, when a path they would write is a symlink or a Windows
# junction, dangling or not (T20).

from __future__ import annotations

import argparse
import errno
import os
import subprocess
import sys
from pathlib import Path

from drifter.check import (
    MODEL_FILES,
    DriftError,
    LocalReader,
    answer,
    generate_models,
    local_sources,
    regenerate_models,
    within_tolerance,
)
from drifter.report import report
from models.common import write_model
from models.structural_model import FULL, KEPT_KINDS


def main(argv: list[str] | None = None) -> int:
    # parses one command, runs it and returns its exit code
    parser = argparse.ArgumentParser(prog="drifter")
    commands = parser.add_subparsers(dest="command", required=True)
    check_cmd = commands.add_parser("check", help="check the code at a commit against the committed /models")
    check_cmd.add_argument("commit", nargs="?", default="HEAD")
    check_cmd.add_argument("--base", help="the commit to judge ownership and the scope from; defaults to the commit's first parent")
    check_cmd.add_argument("--repo", default=".", help="the checkout to check; defaults to the current folder")
    init_cmd = commands.add_parser("init", help="write the first /models from the code at a commit")
    init_cmd.add_argument("commit", nargs="?", default="HEAD")
    init_cmd.add_argument("--force", action="store_true", help="overwrite existing /models files")
    init_cmd.add_argument("--repo", default=".", help="the checkout to write into; defaults to the current folder")
    init_cmd.add_argument(
        "--verbosity", type=int, choices=sorted(KEPT_KINDS), default=FULL,
        help="how much of the code the structural model describes: 1 the modules and their imports, "
             "2 adds the classes, 3 adds the functions and methods, 4 (the default) adds their signatures",
    )
    update_cmd = commands.add_parser("update", help="regenerate structural.json and behavioral.json, accepting drift")
    update_cmd.add_argument("commit", nargs="?", default="HEAD")
    update_cmd.add_argument("--repo", default=".", help="the checkout to write into; defaults to the current folder")
    update_cmd.add_argument(
        "--verbosity", type=int, choices=sorted(KEPT_KINDS), default=None,
        help="change the level and regenerate at it in one step, writing it into scope.json; "
             "without this flag the committed level decides and scope.json is left alone; "
             "lower the level in its own pull request, since a push is also judged at its base's level",
    )
    report_cmd = commands.add_parser("report", help="turn a saved answer of check into GitHub annotations and a job summary")
    report_cmd.add_argument("answer", help="the file holding the JSON that drifter check printed")
    report_cmd.add_argument("--advisory", action="store_true", help="report drift as warnings and exit 0 on it")
    args = parser.parse_args(argv)
    if args.command == "report":
        return report(Path(args.answer), args.advisory)
    try:
        return _command(args)
    except Exception as exc:
        # turns any failure but a drift error into one line and no verdict, so a crash never reads as drift (CLI-1)
        print(f"drifter: {_failure(exc)}", file=sys.stderr)
        if isinstance(exc, BrokenPipeError):
            # points stdout at devnull, so Python's shutdown flush cannot fail a second time and exit 120
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 2


def _command(args: argparse.Namespace) -> int:
    # runs check, init or update and returns its exit code; a drift error is no verdict, exit 2
    try:
        if args.command == "init":
            return _init(Path(args.repo), args.commit, args.force, args.verbosity)
        if args.command == "update":
            models = _models_folder(Path(args.repo))
            if _refuse_links(models.parent, UPDATE_PATHS):
                return 1
            reader = LocalReader(Path(args.repo), args.commit)
            _write(models, regenerate_models(reader, args.verbosity))
            return 0
        sources = local_sources(Path(args.repo), args.commit, args.base)
        verdict = answer(sources)
    except DriftError as exc:
        _print({"drift": None, "drift_error": exc.body()})
        return 2
    # adds the tolerance beside the contract's four fields: it decides the exit code, never aligned (VOL-1)
    tolerated = within_tolerance(verdict, sources)
    _print({**verdict, "within_tolerance": tolerated})
    return 0 if tolerated else 1


def _failure(exc: Exception) -> str:
    # names what failed in one line: git's error line for a git call, else the error's type and text
    if isinstance(exc, subprocess.CalledProcessError):
        lines = [line for line in (exc.stderr or b"").decode("utf-8", "replace").splitlines() if line.strip()]
        errors = [line for line in lines if line.startswith(("fatal:", "error:"))]
        said = (errors or lines or [f"exit status {exc.returncode}"])[-1]
        return " ".join(f"git failed: {said}".split())
    return " ".join(f"{type(exc).__name__}: {exc}".split())


# names the CODEOWNERS files GitHub reads, in the order it looks for them; it uses the first it finds
CODEOWNERS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")
# names every path update writes under the checkout's top folder, each folder on the way included
UPDATE_PATHS = ("models", *(f"models/{name}" for name in MODEL_FILES))
# names every path init writes: update's, and each CODEOWNERS candidate with its folder
INIT_PATHS = (*UPDATE_PATHS, ".github", "docs", *CODEOWNERS)


def _init(repo: Path, commit: str, force: bool, verbosity: int = FULL) -> int:
    # writes the four files into the checkout's top-level /models, refusing to replace one unless
    # forced, then gives /models/ to the runner in CODEOWNERS
    models = _models_folder(repo)
    if _refuse_links(models.parent, INIT_PATHS):
        return 1
    existing = [name for name in MODEL_FILES if (models / name).exists()]
    if existing and not force:
        print(f"drifter: models/{existing[0]} exists; use --force to overwrite", file=sys.stderr)
        return 1
    email = _email(repo)
    if not email:
        print("drifter: set git user.email; init names you as the first rules admin", file=sys.stderr)
        return 1
    _write(models, generate_models(LocalReader(repo, commit), verbosity, admin=email))
    _own_models(models.parent, email)
    return 0


def _email(repo: Path) -> str:
    # reads the git email of the person running init, lowercased, or "" when none is set
    found = subprocess.run(["git", "-C", str(repo), "config", "user.email"], capture_output=True)
    return found.stdout.decode("utf-8").strip().lower()


def _own_models(top: Path, email: str) -> None:
    # appends "/models/ EMAIL" to the CODEOWNERS file GitHub reads, keeping every line, or creates
    # .github/CODEOWNERS; a file that already names an owner of /models/ is left alone
    name = next((name for name in CODEOWNERS if (top / name).is_file()), CODEOWNERS[0])
    path = top / name
    text = path.read_bytes().decode("utf-8") if path.exists() else ""
    if any(line.split()[:1] == ["/models/"] for line in text.splitlines()):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if text and not text.endswith("\n"):
        text += "\n"
    path.write_bytes(f"{text}/models/ {email}\n".encode("utf-8"))
    print(
        f'drifter: wrote "/models/ {email}" to {name}; GitHub accepts an email there only if it belongs to a '
        "GitHub account, and not for managed users",
        file=sys.stderr,
    )


def _models_folder(repo: Path) -> Path:
    # finds the checkout's top-level /models, whichever folder the command runs in
    top = subprocess.run(["git", "-C", str(repo), "rev-parse", "--show-toplevel"], capture_output=True, check=True)
    return Path(top.stdout.decode("utf-8").strip()) / "models"


def _refuse_links(top: Path, names: tuple[str, ...]) -> bool:
    # refuses the first name under top that is a symlink or a Windows junction, dangling or not, so
    # nothing is written through a link a repository commits (T20); call it before any write
    link = next((name for name in names if (top / name).is_symlink() or (top / name).is_junction()), None)
    if link is None:
        return False
    print(f"drifter: {link} is a link; init and update write nothing through a link", file=sys.stderr)
    return True


def _write(models: Path, texts: dict[str, str]) -> None:
    # writes each file's text as UTF-8 bytes, so Windows adds no carriage returns
    models.mkdir(exist_ok=True)
    for name, text in texts.items():
        (models / name).write_bytes(text.encode("utf-8"))


def _print(body: dict) -> None:
    # writes canonical JSON as UTF-8 bytes, so Windows adds no carriage returns
    try:
        sys.stdout.buffer.write(write_model(body).encode("utf-8"))
        sys.stdout.buffer.flush()
    except OSError as exc:
        # raises BrokenPipeError for Windows' EINVAL on a pipe with no reader, as other systems do
        if sys.platform == "win32" and exc.errno == errno.EINVAL:
            raise BrokenPipeError(errno.EPIPE, "Broken pipe") from exc
        raise


if __name__ == "__main__":
    sys.exit(main())
