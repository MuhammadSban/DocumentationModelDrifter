# the load job's closed-loop scenarios, one User class each, picked on the command line with the Sampler:
#   S1, S2: locust -f locustfile.py --headless -u 41 -r 10 -t 2m --host http://IP:8000 S1 Sampler
#   S3:     ... -u 43 S1 Tester Sampler (40 S1 users, 2 Tester, 1 Sampler)
#   S4:     ... -u 61 -r 61 S4 Sampler (a burst of 60 checks)
# every run quits before its first request unless the host is the container's address on the internal network

from __future__ import annotations

import itertools
import os

from locust import HttpUser, constant, events, task
from locust.exception import StopUser
from target import TargetRefused, check

# names the tester's target: the container's own system, as the tester sees it from inside (Tester/own_system.py)
OWN_SYSTEM = "http://127.0.0.1:8000/system"

# names the fixture each check reads; the job publishes these bare repositories under /remotes
REQUESTS = "lt/requests"
HEAD = os.environ.get("LOADTEST_HEAD", "")
# names a saved run the Sampler reads back, from one /analyze the job makes before locust starts
SAVED_RUN = os.environ.get("LOADTEST_ANALYSIS_ID", "")


@events.test_start.add_listener
def refuse_any_other_target(environment, **kwargs):
    # quits the run, exit code 2, when the host is not on the internal network
    try:
        check(environment.host or "", os.environ.get("LOADTEST_ALLOWED_NET", ""))
    except (TargetRefused, ValueError) as exc:
        print(f"target {exc}", flush=True)
        environment.process_exit_code = 2
        environment.runner.quit()


class S1(HttpUser):
    # 40 users repeat one check on the requests fixture
    wait_time = constant(0)

    @task
    def analyze(self):
        self.client.post("/system/analyze", json={"repository": REQUESTS, "commit_id": HEAD})


class S2(HttpUser):
    # 40 users, each on its own bare copy, lt/requests-01 to lt/requests-40
    wait_time = constant(0)
    numbers = itertools.count(1)

    def on_start(self):
        self.repository = f"lt/requests-{next(S2.numbers):02d}"

    @task
    def analyze(self):
        self.client.post("/system/analyze", json={"repository": self.repository, "commit_id": HEAD},
                         name="/system/analyze")


class S4(HttpUser):
    # a burst: each user posts one check, then stops
    wait_time = constant(0)

    @task
    def analyze_once(self):
        self.client.post("/system/analyze", json={"repository": REQUESTS, "commit_id": HEAD})
        raise StopUser()


class Sampler(HttpUser):
    # asks for health and a saved run once a second in every scenario
    fixed_count = 1
    wait_time = constant(1)

    @task
    def sample(self):
        self.client.get("/system/health")
        self.client.get(f"/system/analysis/{SAVED_RUN}", name="/system/analysis/{id}")


class Tester(HttpUser):
    # sets up one tester session against the container's own system and runs it, once; the system holds one
    # test session at a time (GitHub_Connector/course.py), so a second Tester's setup answers 409, as expected
    fixed_count = 2
    wait_time = constant(0)

    @task
    def setup_and_run(self):
        with self.client.post("/tester/test/setup", json={"target_url": OWN_SYSTEM}, catch_response=True) as reply:
            if reply.status_code == 409:
                reply.request_meta["name"] = "tester setup (expected 409)"
                reply.success()
                raise StopUser()
        if reply.status_code == 201:
            self.client.post("/tester/test/run", json={"session_id": reply.json()["session_id"]})
        raise StopUser()
