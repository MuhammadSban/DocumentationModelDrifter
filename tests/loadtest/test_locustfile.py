# checks the locustfile through a real locust Environment: a refused host quits before any request, and the
# second tester setup's 409 counts as expected; the HTTP layer is a stub, so nothing leaves the machine

import pytest

locust = pytest.importorskip("locust")

import gevent  # noqa: E402  (installed with locust)
from locust.clients import HttpSession  # noqa: E402
from locust.env import Environment  # noqa: E402

import locustfile  # noqa: E402

NET = "172.30.0.0/16"


@pytest.fixture
def no_network(monkeypatch):
    # fails the test on any request a user tries to send
    def refuse(self, method, url, *args, **kwargs):
        raise AssertionError(f"a request was sent: {method} {url}")

    monkeypatch.setattr(HttpSession, "request", refuse)


def test_a_railway_host_quits_the_run_before_any_request(monkeypatch, no_network):
    monkeypatch.setenv("LOADTEST_ALLOWED_NET", NET)
    env = Environment(user_classes=[locustfile.S1], host="https://example.up.railway.app", events=locust.events)
    runner = env.create_local_runner()
    runner.start(user_count=2, spawn_rate=10)
    gevent.sleep(0.5)
    assert env.process_exit_code == 2
    assert runner.user_count == 0
    assert env.stats.total.num_requests == 0


def test_a_second_tester_setup_answered_409_counts_as_expected(monkeypatch):
    # the system allows one test session at a time (course.py), so the second setup's 409 is not a failure
    import requests

    def stub(self, method, url, *args, **kwargs):
        reply = requests.Response()
        reply.status_code, reply._content, reply.url = 409, b'{"message": "another test session is active"}', url
        return reply

    monkeypatch.setattr(requests.Session, "request", stub)
    monkeypatch.setenv("LOADTEST_ALLOWED_NET", NET)
    env = Environment(user_classes=[locustfile.Tester], host="http://172.30.0.2:8000", events=locust.events)
    runner = env.create_local_runner()
    runner.start(user_count=1, spawn_rate=10)
    gevent.sleep(0.5)
    runner.quit()
    expected = env.stats.get("tester setup (expected 409)", "POST")
    assert expected.num_requests == 1
    assert env.stats.total.num_failures == 0
