# serves the tester under /tester: the course's POST /test/setup, POST /test/run and GET /test/report
# (pod-tester.openapi.yml), plus the /tester page, its test catalog, its live progress and the pytest group runner

from __future__ import annotations

import re
import threading
import uuid
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool

from Tester import client, own_system, pod_tests, unit_tests
from Tester.client import NoReply, Refused

# names Team 16's system base URL, shown on the page; empty hides it
TEAM16_SYSTEM_URL = "https://doc-tracker-team16.onrender.com/system"

# matches a system base URL with no query, fragment or credentials (SetupRequest.target_url)
TARGET_URL = re.compile(r"^https?://[^\s?#@]+$")
SOURCES = ("tester", "system", "communication", "unknown")
PAGE = Path(__file__).resolve().parent / "page.html"

router = APIRouter(prefix="/tester", tags=["tester"])

# holds sessions in memory, cleared by a restart as the contract allows (§2)
SESSIONS: dict[str, dict] = {}
LOCK = threading.Lock()
# caps the sessions kept, in seat order; the oldest finished, then never run, makes room
MAX_SESSIONS = 50
# lets one pytest group run at a time, each is a subprocess beside real checks
UNIT_LOCK = threading.Lock()


def _error(status: int, message: str, source: str = "tester") -> JSONResponse:
    # answers with the course's test-route error body
    return JSONResponse(status_code=status, content={"message": message, "source": source})


async def _object(request: Request) -> dict:
    # reads a JSON object body, {} when the body is missing or not an object
    try:
        body = await request.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


@router.post("/test/setup", status_code=201)
async def test_setup(request: Request):
    # creates a session and waits for the target's system setup, passing a failure through unchanged
    target = (await _object(request)).get("target_url")
    if not isinstance(target, str) or not TARGET_URL.match(target):
        return _error(400, "target_url is required: a system base URL such as https://host/system")
    target = target.rstrip("/")
    session_id = str(uuid.uuid4())
    if not _take_seat(session_id, target):
        return _error(500, f"the tester holds {MAX_SESSIONS} sessions, each running or being set up; retry later")
    ready = False
    try:
        try:
            reply = await run_in_threadpool(client.call, "POST", target + "/test/setup",
                                            {"session_id": session_id, "setup": {}})
        except Refused as exc:
            # answers a target the hosted tester will not call as a target_url it does not accept (W1-8)
            return _error(400, f"target_url is not accepted: {exc}")
        except NoReply as exc:
            return _error(500, f"system setup gave no answer: {exc}", "communication")
        if not 200 <= reply.status < 300:
            body = reply.body if isinstance(reply.body, dict) else {}
            given, named = body.get("message"), body.get("source")
            message = given if isinstance(given, str) and given else _fallback_message(reply)
            source = named if isinstance(named, str) and named in SOURCES else "system"
            return _error(reply.status, message, source)
        with LOCK:
            SESSIONS[session_id]["state"] = "ready"
        ready = True
        return {"session_id": session_id}
    finally:
        if not ready:
            # frees the seat of a setup that failed, so it never counts against the cap
            with LOCK:
                SESSIONS.pop(session_id, None)


def _fallback_message(reply: client.Reply) -> str:
    # words a failed setup whose body gives no message; a 3xx names where it pointed, never an empty URL
    if not 300 <= reply.status < 400:
        return f"system setup answered {reply.status}"
    where = f"a redirect to {reply.new_url}" if reply.new_url else "a redirect with no Location header"
    return f"system setup answered {reply.status}, {where}; the tester does not follow redirects"


def _take_seat(session_id: str, target: str) -> bool:
    # reserves a seat before setup calls out; at the cap drops the oldest done, else the oldest
    # ready session, and refuses when every seat is running or still in setup
    with LOCK:
        if len(SESSIONS) >= MAX_SESSIONS:
            for state in ("done", "ready"):
                oldest = next((sid for sid, s in SESSIONS.items() if s["state"] == state), None)
                if oldest is not None:
                    del SESSIONS[oldest]
                    break
            else:
                return False
        SESSIONS[session_id] = {"report": None, "results": [], "state": "setup", "target_url": target}
        return True


@router.post("/test/run")
async def test_run(request: Request):
    # runs the test list once for a session and returns the complete report; a run its limit ended
    # answers 500 and keeps the available results for GET /test/report (contract §6)
    session_id = (await _object(request)).get("session_id")
    if not isinstance(session_id, str) or not session_id:
        return _error(400, "session_id is required")
    with LOCK:
        session = SESSIONS.get(session_id)
        if session is None:
            return _error(404, f"session {session_id} is unknown")
        if session["state"] != "ready":
            return _error(409, f"session {session_id} already ran or is running")
        session["state"] = "running"
    try:
        # appends each result to the session as it is decided, so GET /tester/progress can show the run live
        report = await run_in_threadpool(pod_tests.run_suite, session["target_url"], session_id,
                                         on_result=session["results"].append,
                                         own=own_system.is_own(session["target_url"]))
    except Exception as exc:
        session["state"] = "done"
        return _error(500, f"tester aborted: {type(exc).__name__}: {exc}")
    session.update(report=report, state="done")
    if pod_tests.limit_reached(report):
        return _error(500, pod_tests.LIMIT_REACHED)
    return report


@router.get("/test/report")
def test_report(session_id: str | None = None):
    # returns a session's stored report without running tests
    if not session_id:
        return _error(400, "session_id query parameter is required")
    session = SESSIONS.get(session_id)
    if session is None:
        return _error(404, f"session {session_id} is unknown")
    if session["state"] != "done":
        return _error(409, f"the suite of session {session_id} has not ended, retry later")
    if session["report"] is None:
        return _error(500, "the tester aborted before storing any results")
    return session["report"]


@router.get("/progress", include_in_schema=False)
def progress(session_id: str | None = None):
    # returns a session's state and the results decided so far, polled by the page during a run
    if not session_id:
        return _error(400, "session_id query parameter is required")
    session = SESSIONS.get(session_id)
    if session is None:
        return _error(404, f"session {session_id} is unknown")
    return {"results": list(session["results"]), "session_id": session_id, "state": session["state"]}


@router.get("", include_in_schema=False)
def page() -> FileResponse:
    # serves the page that lists and runs the tests
    return FileResponse(PAGE, media_type="text/html")


@router.get("/catalog", include_in_schema=False)
def catalog() -> dict:
    # lists the pod tests, the pytest groups and the preset targets for the page
    return {
        "pod": pod_tests.catalog(),
        "team16_url": TEAM16_SYSTEM_URL,
        "unit_groups": [{"key": key, "title": title} for key, title in unit_tests.GROUPS.items()],
    }


@router.post("/unit/{group}", include_in_schema=False)
def unit(group: str):
    # runs one pytest group, 404 for a folder the page does not offer, 409 while another group runs
    if group not in unit_tests.GROUPS:
        return _error(404, f"unknown test group {group}")
    if not UNIT_LOCK.acquire(blocking=False):
        return _error(409, "another test group is running, retry when it ends")
    try:
        return unit_tests.run_group(group)
    finally:
        UNIT_LOCK.release()
