"""Pytest plugin injected into the target repo's test run.

Writes one JSON record per test node id with its outcome and a short failure
message, so RepoMint never has to parse human-oriented pytest output.
"""
import json
import os

_RESULTS = {}


def pytest_runtest_logreport(report):
    nid = report.nodeid
    prev = _RESULTS.get(nid)
    if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
        msg = ""
        if report.failed:
            crash = getattr(getattr(report, "longrepr", None), "reprcrash", None)
            msg = (crash.message if crash is not None else str(report.longrepr))[:600]
        outcome = report.outcome
        if hasattr(report, "wasxfail"):
            outcome = "xfail"
        _RESULTS[nid] = {"outcome": outcome, "message": msg}
    elif report.when == "teardown" and report.failed and prev is not None:
        prev["outcome"] = "failed"
        prev["message"] = prev.get("message") or "teardown failed"


def pytest_collectreport(report):
    if report.failed:
        _RESULTS["__collection__::" + report.nodeid] = {
            "outcome": "error",
            "message": str(report.longrepr)[:600],
        }


def pytest_sessionfinish(session, exitstatus):
    out = os.environ.get("REPOMINT_RESULTS")
    if out:
        with open(out, "w") as fh:
            json.dump(_RESULTS, fh)
