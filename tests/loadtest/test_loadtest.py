# checks the open-loop script's exits: 2 for a refused target, before any connection; 3 at the generator's limit

import asyncio

import loadtest
import pytest

ARGS = ["--allowed-net", "172.30.0.0/16", "--repository", "lt/requests", "--commit", "a" * 40,
        "--fixture", "plain", "--rate", "1", "--saved-run", "an-x"]


@pytest.mark.parametrize("host", ["8.8.8.8", "localhost", "documentationmodeldrifter-production.up.railway.app"])
def test_a_refused_target_exits_2_without_any_connection(host, monkeypatch, tmp_path, capsys):
    def no_connection(*args, **kwargs):
        raise AssertionError("a refused target must receive nothing")

    monkeypatch.setattr(asyncio, "open_connection", no_connection)
    assert loadtest.main(["--host", host, "--out", str(tmp_path), *ARGS]) == 2
    assert "refused" in capsys.readouterr().err


def level_row(**changes):
    # a level row in which the generator kept up, with the given columns changed
    return {"fixture": "plain", "offered_per_s": 100.0, "achieved_send_per_s": 100.0,
            "pct_client_socket_exhausted": 0.0, "loop_lag_p99_s": 0.01, **changes}


@pytest.mark.parametrize(
    "changes",
    [{"achieved_send_per_s": 90.0}, {"pct_client_socket_exhausted": 25.4}, {"loop_lag_p99_s": 1.5}],
)
def test_a_level_the_generator_could_not_keep_up_with_exits_3(changes, capsys):
    assert loadtest.finish(level_row(**changes)) == 3
    assert "GENERATOR LIMIT at 100/s" in capsys.readouterr().out


def test_a_level_the_generator_kept_up_with_exits_0(capsys):
    assert loadtest.finish(level_row()) == 0
    assert "LEVEL plain 100/s done" in capsys.readouterr().out


def test_a_malformed_allowed_net_exits_2(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(asyncio, "open_connection", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sent")))
    args = [a if a != "172.30.0.0/16" else "not-a-cidr" for a in ARGS]
    assert loadtest.main(["--host", "172.30.0.2", "--out", str(tmp_path), *args]) == 2
    assert "not-a-cidr" in capsys.readouterr().err
