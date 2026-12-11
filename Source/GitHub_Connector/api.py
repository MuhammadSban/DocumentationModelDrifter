# serves the v1 API under /system: analyze and the run store, plus the course routes from course.py, and the console at /

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response

from drifter import check
from Frontend import model_drift
from Frontend.model_loader import OWNERSHIP_FILE, SCOPE_FILE, models_from_dicts
from Frontend.model_viewer import render
from GitHub_Connector import course, rules, runs
from Tester import api as tester
from GitHub_Connector.analysis import analyze, arrival_deadline, generate, slot_until, validate
from GitHub_Connector.fetch import fetch
from GitHub_Connector.schemas import (
    AnalysisError,
    AnalysisRequest,
    AnalysisResult,
    ErrorBody,
    ErrorCode,
    GenerateResult,
)
from GitHub_Connector.settings import build_label, require_volume_on_railway, storage

# maps every contract error code to its HTTP status, the one table all failures go through
STATUS_FOR = {
    ErrorCode.INVALID_REQUEST: 400,
    ErrorCode.REPOSITORY_NOT_FOUND: 404,
    ErrorCode.COMMIT_NOT_FOUND: 404,
    ErrorCode.ANALYSIS_NOT_FOUND: 404,
    ErrorCode.ANALYSIS_FAILED: 500,
    ErrorCode.STORAGE_FAILED: 500,
}


_ERRORS: dict[int | str, dict[str, Any]] = {400: {"model": ErrorBody}, 404: {"model": ErrorBody}, 500: {"model": ErrorBody}}

@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # checks the run store before serving, so a deploy without a volume fails its healthcheck (D6)
    require_volume_on_railway()
    yield


app = FastAPI(
    title="DocumentationDrifter",
    lifespan=lifespan,
    openapi_url="/system/openapi.json",
    docs_url=None,  # serves the contract's routes and the console, no docs pages
    redoc_url=None,
)
router = APIRouter(prefix="/system")

# finds the console beside the connector, Source/ ships whole in the image
FRONTEND = Path(__file__).resolve().parents[1] / "Frontend"
CONSOLE = FRONTEND / "index.html"


def _json(data: bytes, status: int = 200) -> Response:
    # returns bytes as they are, so GET serves the saved run unchanged
    return Response(content=data, status_code=status, media_type="application/json")


@app.exception_handler(AnalysisError)
def _analysis_error(_, exc: AnalysisError) -> JSONResponse:
    # turns a failed analysis into its status and an ErrorBody
    return JSONResponse(status_code=STATUS_FOR[exc.code], content=exc.body().model_dump(mode="json"))


@app.exception_handler(Exception)
def _crash(request: Request, exc: Exception) -> JSONResponse:
    # answers any unexpected failure as 500 in the error shape of the route's family, never a bare 500
    if request.url.path.startswith(router.prefix + course.router.prefix + "/"):
        return course.course_error(500, "The request failed unexpectedly")
    return _analysis_error(None, AnalysisError(ErrorCode.ANALYSIS_FAILED, "The analysis failed unexpectedly"))


@app.exception_handler(RequestValidationError)
def _bad_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    # answers FastAPI's own validation failures as 400, never 422, in the error shape of the route's family
    if request.url.path.startswith(router.prefix + course.router.prefix + "/"):
        return course.course_error(400, course.describe(exc.errors()[0]))
    err = AnalysisError(ErrorCode.INVALID_REQUEST, _describe(exc.errors()[0]))
    return _analysis_error(None, err)


def _describe(error: dict) -> str:
    # words the first validation error the way a caller can act on
    loc = [part for part in error.get("loc", ()) if part != "body"]
    field = loc[0] if loc and isinstance(loc[0], str) else None
    if field is None or error.get("type") == "json_invalid":
        return "request body must be a JSON object"
    missing = error.get("type") == "missing" or error.get("input", ...) is None
    if missing and field in ("repository", "commit_id"):
        return f"{field} is required"
    return f"{field} has the wrong type"


@router.post("/analyze", response_model=AnalysisResult, responses=_ERRORS)
def post_analyze(request: AnalysisRequest) -> Response:
    # runs one analysis and returns the bytes that were saved
    return _json(runs.dump(_audited("analyze", request, analyze(request))))


@router.post("/generate", response_model=GenerateResult, responses=_ERRORS)
def post_generate(request: AnalysisRequest) -> GenerateResult:
    # returns the four /models files as drifter init would write them, saving nothing
    return _audited("generate", request, generate(request))


@router.get("/analysis/{analysis_id:path}", response_model=AnalysisResult, responses={404: {}})
def get_analysis(analysis_id: str) -> Response:
    # serves a saved run byte for byte, any unknown or malformed id gets the same 404
    data = runs.load(analysis_id)
    if data is None:
        # matches the reference service's body for a run that doesn't exist (probed 2026-10-17)
        message = f"analysis {analysis_id} does not exist"
        return _analysis_error(None, AnalysisError(ErrorCode.ANALYSIS_NOT_FOUND, message))
    return _json(data)


@router.get("", include_in_schema=False)
def index() -> dict:
    # lists the routes for a person who opens plain /system, kept out of the OpenAPI document
    return {
        "service": "DocumentationDrifter",
        "routes": [
            "GET /system/health",
            "POST /system/analyze",
            "POST /system/generate",
            "GET /system/analysis/{analysis_id}",
            "POST /system/test/setup",
            "GET /system/test/report?session_id=...",
        ],
    }


@router.get("/health")
async def health() -> dict[str, object]:
    # answers the warm-up call on the event loop, so waiting checks never hold it up; model_drift lets
    # testers skip the prose tests (contract §1)
    return {
        "status": "ok",
        "tool_version": build_label(),
        "config_version": rules.config_version(),
        "storage": storage(),
        "features": ["model_drift"],
    }


@app.get("/", include_in_schema=False)
def console() -> FileResponse:
    # serves the console page, kept out of the OpenAPI document so the contract stays the same
    return FileResponse(CONSOLE, media_type="text/html")


@app.get("/app.css", include_in_schema=False)
def stylesheet() -> FileResponse:
    # serves the design the console and the model viewer share, the one file the page asks for
    return FileResponse(FRONTEND / "app.css", media_type="text/css")


@app.get("/models/view", include_in_schema=False)
def models_view(
    repository: str,
    commit_id: str,
    verbosity: Annotated[int | None, Query(ge=1, le=4)] = None,
    volatility: Annotated[int | None, Query(ge=1, le=4)] = None,
    panel: str | None = None,
) -> Response:
    # renders one commit's models as the page the console's Models view frames: the structural
    # model regenerated at that commit, the repository's own ownership rules beside it, and the
    # naive drift chip comparing the commit with the one before it. Kept out of the OpenAPI
    # document, being the console's own route and not part of the contract.
    #
    # A whole page, framed rather than injected: the console styles .dot, .row and .sub for its
    # watchlist, which are the classes the ownership map draws itself with.
    #
    # verbosity previews the models at one level of the ladder without committing it; absent, the
    # page shows the level the repository itself declares. A level outside the ladder is a 422 from
    # Query, before any clone, so the panel can never ask for a level no generator has.
    deadline = arrival_deadline()
    validate(AnalysisRequest(repository=repository, commit_id=commit_id))
    # takes a check slot like analyze, so the page cannot swamp real checks
    with slot_until(deadline), fetch(repository, commit_id, None, deadline) as cmp:
        found, refused = model_drift.committed(cmp, cmp.head)
        parsed = {name: model for name, model in found.items() if name in (OWNERSHIP_FILE, SCOPE_FILE)}
        # names each file over the check's limit or not parseable, drawn where its model would be (PAGE-1)
        errors = {name: error for name, error in refused.items() if name in (OWNERSHIP_FILE, SCOPE_FILE)}
        # the repository's own ownership.json wins. Absent, ownership is mined from history as
        # drifter init proposes it, rather than the page reporting that it has none: most
        # repositories have committed no /models at all. The page says which of the two it shows.
        # One over the limit is present, so it is not replaced by a proposal.
        derived = OWNERSHIP_FILE not in parsed and OWNERSHIP_FILE not in errors
        if derived:
            parsed[OWNERSHIP_FILE] = check.proposed_ownership(cmp)
        # the scope the page actually trimmed by, so a repository that declares none still shows
        # code rather than every path in its history. One over the limit is not replaced in what
        # is drawn, so ownership is drawn untrimmed; only the two levels below read the default.
        scope = parsed[SCOPE_FILE] if SCOPE_FILE in parsed else check.default_scope(cmp.tree())
        if SCOPE_FILE not in errors:
            parsed[SCOPE_FILE] = scope
        # the level this repository commits, which the page names beside the one it is drawing
        committed_level = check.verbosity_of(scope)
        # how many changed elements a model may carry and stay within tolerance: the repository's
        # own, unless the console is previewing another
        committed_volatility = check.parameters_of(scope)["volatility"]
        tolerance = check.TOLERATED.get(volatility or committed_volatility, 0)
        changed: dict[str, bool] = {}
        note = None
        fresh: dict[str, dict] = {}
        try:
            # the same level on both sides: the chip means "changed since the commit before", so a
            # head drawn at the previewed level against a base at the committed one would report
            # the preview itself as drift
            fresh = model_drift.snapshot(cmp, cmp.head, verbosity)
            parsed.update(fresh)
            if cmp.base is not None:
                changed = model_drift.drifted(
                    model_drift.snapshot(cmp, cmp.base, verbosity), fresh, tolerance
                )
        except model_drift.FileRefused as exc:
            note = str(exc)
            # names the file in the panels of the models the head could not regenerate (PAGE-1);
            # a base over the limit leaves the head's models drawn, and the note says why
            if not fresh:
                errors.update({f"{name}.json": note for name in check.GENERATORS})
        except model_drift.SnapshotFailed as exc:
            note = str(exc)
        models = models_from_dicts(parsed, f"{repository} @ {cmp.head[:7]}")
        verdict = model_drift.Verdict(head=cmp.head, base=cmp.base, changed=changed, note=note)
    page = render(
        models,
        verdict,
        derived=derived,
        drawn_level=verbosity if verbosity is not None else committed_level,
        committed_level=committed_level,
        route="/models/view",
        repository=repository,
        commit_id=commit_id,
        # the console frames this page under a verbosity slider of its own and asks for panel=off,
        # so the page keeps its note and leaves the stops to the one control the reader can see
        panel=panel != "off",
        drawn_volatility=volatility or committed_volatility,
        committed_volatility=committed_volatility,
        errors=errors,
    )
    return Response(page, media_type="text/html")


router.include_router(course.router)
app.include_router(router)
# serves the tester beside the system in one app (phase4.md Q7); course.py counts only this package's lines
app.include_router(tester.router)


# the two additions below, and their imports, sit at the end of the file so that the line numbers
# the models cite stay true

import sys  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

from starlette.datastructures import MutableHeaders  # noqa: E402
from starlette.types import ASGIApp, Message, Receive, Scope, Send  # noqa: E402


def _audited(route: str, request: AnalysisRequest, result):
    # prints one line per answered check and returns the result: when, which route, which repository
    # and commits, and the saved run's id (T29). The caller's address is left out until the proxy's
    # header is trusted (OA2). Every field has passed validate, so none can carry a line break. It goes
    # to stderr, as a log line, since stdout is where the CLI's answer goes when both run in one process
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    base = request.base_commit or "-"
    run = getattr(result, "analysis_id", "-")
    print(f"check {now} {route} {request.repository} {request.commit_id} base={base} analysis={run}", file=sys.stderr, flush=True)
    return result


class SecurityHeaders:
    # sets two headers on every HTTP response: no page of ours is framed by another site, and no
    # answer is read as another type than the one it states (T28). No Content-Security-Policy: the
    # console loads a third-party script and fonts (D7.5)
    def __init__(self, inner: ASGIApp) -> None:
        self.inner = inner

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.inner(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "SAMEORIGIN"
            await send(message)

        await self.inner(scope, receive, send_with_headers)


app.add_middleware(SecurityHeaders)
