# runs a fake target system on a local port that answers like a system meeting the contract, with switches to break it

import copy
import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

import pytest

from Tester.pod_tests import CASES, MODEL_CASES, MODEL_REPOSITORY, REPOSITORY

BY_REQUEST = {(c["request"]["commit_id"], c["request"].get("base_commit")): c for c in CASES.values()}
MODEL_BY_COMMIT = {c["request"]["commit_id"]: c for c in MODEL_CASES.values() if "drift" in c["expected"]}
CODE = {"basis": "fake line coverage", "covered": 3, "total": 10}


class FakeTarget:
    # holds the fake system's switches and saved results; url is its /system base
    def __init__(self):
        self.features = None  # None leaves features out of /health
        self.health_status = 200
        self.analyze_status = None  # a status every /analyze answers with instead of a result
        self.analyze_delay = 0.0
        self.analyze_delay_from = 1  # the first /analyze call, counted from 1, that waits analyze_delay
        self.analyze_calls = 0
        self.break_case = None  # a case whose changes come back empty
        self.break_generate = None  # a /models file whose text /generate returns changed
        self.break_drift_case = None  # a model fixture case whose drift_error code, or else drift order, is wrong
        self.flip_aligned_case = None  # a model fixture case whose drift.aligned comes back flipped
        self.flip_aligned_from = 1  # the first answer of that case, counted from 1, that is flipped
        self.model_answers = {}  # how many answers each model fixture case has had
        self.model_status = "SUCCESS"  # the status every model fixture answer carries
        self.setup_answer = (201, None)
        self.setup_calls = 0  # how many system setups reached the target
        self.saved = {}
        self.url = ""

    def analyze(self, raw: bytes):
        if self.analyze_status:
            return self.analyze_status, {"code": "ANALYSIS_FAILED", "message": "down"}
        self.analyze_calls += 1
        if self.analyze_calls >= self.analyze_delay_from:
            time.sleep(self.analyze_delay)
        invalid = 400, {"code": "INVALID_REQUEST", "message": "bad request"}
        try:
            request = json.loads(raw)
        except ValueError:
            return invalid
        if not isinstance(request, dict) or not isinstance(request.get("commit_id"), str) \
                or not isinstance(request.get("repository"), str) or "/" not in request["repository"]:
            return invalid
        if request["repository"] == MODEL_REPOSITORY:
            return self.analyze_model(request["commit_id"])
        if request["repository"] != REPOSITORY:
            return 404, {"code": "REPOSITORY_NOT_FOUND", "message": "no such repository"}
        case = BY_REQUEST.get((request["commit_id"], request.get("base_commit")))
        if case is None:
            return 404, {"code": "COMMIT_NOT_FOUND", "message": "no such commit"}
        expected = copy.deepcopy(case["expected"])
        if case["case"] == self.break_case:
            expected["changes"] = []
        body = {**expected, "analysis_id": uuid.uuid4().hex, "created_at": "now", "repository": REPOSITORY,
                "tool_version": "fake"}
        self.saved[body["analysis_id"]] = body
        return 200, body

    def analyze_model(self, commit_id: str):
        # answers a model fixture case with its expected drift, and the empty fields of a SUCCESS result
        case = MODEL_BY_COMMIT.get(commit_id)
        if case is None:
            return 404, {"code": "COMMIT_NOT_FOUND", "message": "no such commit"}
        expected = copy.deepcopy(case["expected"])
        if case["case"] == self.break_drift_case and expected["drift"] is None:
            expected["drift_error"] = {"code": "INVALID_MODELS", "message": "broken"}
        elif case["case"] == self.break_drift_case:
            expected["drift"]["behavioral"].reverse()
        self.model_answers[case["case"]] = self.model_answers.get(case["case"], 0) + 1
        if case["case"] == self.flip_aligned_case and self.model_answers[case["case"]] >= self.flip_aligned_from:
            expected["drift"]["aligned"] = not expected["drift"]["aligned"]
        return 200, {**expected, "analysis_id": uuid.uuid4().hex, "changes": [], "issues": [],
                     "repository": MODEL_REPOSITORY, "status": self.model_status}

    def generate(self, raw: bytes):
        # answers L0 with its expected /models texts, plus an ownership.json no tester compares
        request = json.loads(raw)
        case = MODEL_CASES["L0-generate"]
        if request != case["request"]:
            return 404, {"code": "COMMIT_NOT_FOUND", "message": "no such commit"}
        files = {**case["expected"]["files"], "ownership.json": "{}\n"}
        if self.break_generate:
            files[self.break_generate] += " "
        return 200, {"files": files, "head_commit": request["commit_id"], "repository": MODEL_REPOSITORY,
                     "tool_version": "fake"}


def _handler(fake: FakeTarget):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.partition("?")[0]
            if path == "/system/health":
                health = {"config_version": "mapping-v1.1", "status": "ok", "tool_version": "fake"}
                if fake.features is not None:
                    health["features"] = fake.features
                self._send(fake.health_status, health)
            elif path.startswith("/system/analysis/"):
                found = fake.saved.get(unquote(path[len("/system/analysis/"):]))
                if found:
                    self._send(200, found)
                else:
                    self._send(404, {"code": "ANALYSIS_NOT_FOUND", "message": "unknown id"})
            elif path == "/system/test/report":
                self._send(200, {"coverage": {"code": CODE}, "session_id": "any"})
            else:
                self._send(404, {"message": "no route", "source": "system"})

        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if self.path == "/system/analyze":
                self._send(*fake.analyze(raw))
            elif self.path == "/system/generate":
                self._send(*fake.generate(raw))
            elif self.path == "/system/test/setup":
                fake.setup_calls += 1
                status, body = fake.setup_answer
                self._send(status, body or {"session_id": json.loads(raw)["session_id"]})
            else:
                self._send(404, {"message": "no route", "source": "system"})

    return Handler


@pytest.fixture
def fake():
    target = FakeTarget()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(target))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    target.url = f"http://127.0.0.1:{server.server_address[1]}/system"
    yield target
    server.shutdown()
    server.server_close()


@pytest.fixture
def closed_url():
    # gives a URL on a port nothing listens on
    server = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    port = server.server_address[1]
    server.server_close()
    return f"http://127.0.0.1:{port}/system"


class LocalServer:
    # a target on 127.0.0.1 that counts its hits and answers with a set status, headers and JSON body
    def __init__(self):
        self.hits = 0
        self.status = 200
        self.headers = {}
        self.body = {}
        self.url = ""


def _local_handler(target: LocalServer):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _answer(self):
            target.hits += 1
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            data = json.dumps(target.body).encode()
            self.send_response(target.status)
            for name, value in target.headers.items():
                self.send_header(name, value)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = _answer

    return Handler


@pytest.fixture
def local_server():
    # starts as many local servers as a test asks for, each stopped at the end
    servers = []

    def start():
        target = LocalServer()
        server = ThreadingHTTPServer(("127.0.0.1", 0), _local_handler(target))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        target.url = f"http://127.0.0.1:{server.server_address[1]}/system"
        return target

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()
