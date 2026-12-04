"""Verify the published counts against the retained synthetic trial and interface records."""
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise SystemExit("Check failed: " + message)


def verify_hashes():
    files = set()
    for item in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = item.split("  ", 1)
        require(name not in files, "duplicate checksum entry: " + name)
        actual = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        require(actual == digest, "content digest: " + name)
        files.add(name)
    print(f"{len(files)} archived files match their SHA-256 digest.")


def verify_engine(engine):
    records = [
        json.loads(line)
        for line in (ROOT / "records" / (engine + ".jsonl")).read_text(encoding="utf-8").splitlines()
        if line
    ]
    require(len(records) == 1300 and len({r["trial"] for r in records}) == 1300, engine + " trial IDs")
    windows = Counter()
    summary = {width: Counter() for width in (2, 5, 10, 20)}
    for row in records:
        width = row["writers"]
        window = row["windowMs"]
        calls = row["calls"]
        require(width in summary and window in (0, 10, 50, 200), engine + " experimental cell")
        require(len(calls) == width and {c["writer"] for c in calls} == set(range(1, width + 1)), "writer slots")
        require(all(math.isfinite(c["ms"]) and c["ms"] >= 0 for c in calls), "call timings")
        require(math.isfinite(row["joinMs"]) and row["joinMs"] >= 0, "join timing")
        outcomes = Counter(c["outcome"] for c in calls)
        require(set(outcomes) <= {"success", "already decided", "other"}, "known caller outcomes")
        winners = [c for c in calls if c["outcome"] == "success"]
        require(len(winners) <= 1, "more than one successful caller")
        if winners:
            require(row["decision"] == ("APPROVED" if winners[0]["approve"] else "REJECTED"), "winner versus saved decision label")
            require(row["consistent"] is True, "the live check of stored status, date, owner and cleared slot")
        else:
            require(row["decision"] == "PENDING" and row["consistent"] is False, "unresolved request")
        expected_losers = outcomes["already decided"] == width - 1
        require(row["expectedResponses"] == expected_losers, "recorded expected-response flag")
        cell = summary[width]
        cell.update(outcomes)
        cell["requests"] += 1
        cell["calls"] += width
        cell["pending"] += row["decision"] == "PENDING"
        cell["strict"] += bool(winners) and expected_losers
        windows[width, window] += 1
    require(all(windows[w, ms] == (250 if w == 2 else 25) for w in summary for ms in (0, 10, 50, 200)), "balanced caller widths and arrival windows")
    totals = sum(summary.values(), Counter())
    high = totals - summary[2]
    require(totals["calls"] == 5500 and summary[2]["strict"] == 1000, engine + " paired controls")
    actual = (high["success"], high["strict"], totals["pending"], totals["already decided"], totals["other"])
    expected = (300, 300, 0, 4200, 0) if engine == "postgres" else (275, 160, 25, 2674, 1551)
    require(actual == expected, engine + " high-contention and call totals")
    print(f"{engine}: {totals['requests']} requests, {totals['calls']} calls. Among 300 higher-contention requests, "
          f"{high['success']} resolved, {high['strict']} met the full DP2 rule, {high['pending']} stayed pending. "
          f"Unexpected caller responses: {totals['other']}.")


def verify_interface():
    report = read_json("interface/browser-matrix.json")
    actual = Counter()
    workflows = set()
    for suite in report["suites"]:
        for spec in suite["specs"]:
            title = spec["title"]
            workflows.add(title)
            for execution in spec["tests"]:
                runs = execution["results"]
                require(len(runs) == 1 and runs[0]["status"] == "passed", title + " final run")
                actual[title, execution["projectName"]] += 1
    engines = ("chromium", "firefox", "webkit")
    names = [engine + " " + size for engine in engines for size in ("Desktop", "Mobile")]
    require(len(workflows) == 5 and len(actual) == 30, "browser denominators")
    require(all(actual[title, name] == 1 for title in workflows for name in names), "browser coverage")
    require(report["stats"]["expected"] == 30 and report["stats"]["unexpected"] == 0, "browser status")
    before = read_json("interface/axe-and-keyboard-before.json")
    after = read_json("interface/axe-and-keyboard-after.json")
    require(len(before["rows"]) == len(after["rows"]) == 12, "accessibility observations")
    require(sum(len(r["violations"]) for r in before["rows"]) == 2, "pre-fix affected combinations")
    require(all(not r["violations"] for r in after["rows"]), "post-fix detectable violations")
    require(len(after["keyboard"]) == 2 and all(k["escapeClosed"] and k["cancelFocusReturned"] for k in after["keyboard"]), "keyboard focus")
    metrics = read_json("interface/lighthouse-all-runs.json")
    cells = Counter((r["route"], r["mode"]) for r in metrics)
    require(len(cells) == 6 and set(cells.values()) == {3}, "Lighthouse repetitions")
    csv_file = (ROOT / "interface/browser-runs.csv").open(encoding="utf-8", newline="")
    with csv_file as file:
        require(len(list(csv.DictReader(file))) == 30, "browser CSV")
    print("5 workflows × 3 engines × 2 starting viewports = 30 passes. 12 post-fix accessibility observations, 2 keyboard checks and 18 Lighthouse navigations verified.")


def verify_services():
    """Check the recorded Node test-runner totals and the number of passed test rows."""
    lines = (ROOT / "quality/service-c8.log").read_text(encoding="utf-8").splitlines()
    totals = ("tests 25", "pass 25", "fail 0", "skipped 0", "cancelled 0", "todo 0")
    require(all("ℹ " + line in lines for line in totals), "service runner totals")
    require(sum(line.startswith("✔ ") and line.endswith("ms)") for line in lines) == 25, "service test rows")
    print("25 service tests passed, with zero failures, skips or cancellations.")


if __name__ == "__main__":
    verify_hashes()
    verify_services()
    for database in ("postgres", "sqlite"):
        verify_engine(database)
    verify_interface()
    print("The recorded agreement flag comes from the database read-back in scripts/decision-trials.ts.txt. Individual old and new dates are checked by that harness during a fresh run.")
