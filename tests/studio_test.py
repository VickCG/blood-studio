"""Integration tests that drive a running Blood Studio binary over HTTP."""

from contextlib import contextmanager
from pathlib import Path
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BINARY = os.environ.get("STUDIO_BINARY", str(ROOT / "blood-studio"))


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def call(base, method, path, body=None, headers=None):
    data = None if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
    merged = {} if body is None else {"Content-Type": "application/json"}
    merged.update(headers or {})
    request = urllib.request.Request(base + path, data=data, headers=merged, method=method)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw.decode()


def wait_until_ready(base, process):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(process.stderr.read())
        try:
            urllib.request.urlopen(base + "/", timeout=1).close()
            return
        except OSError:
            time.sleep(0.05)
    raise RuntimeError("Studio did not start")


@contextmanager
def studio(directory, extra=(), environment=None):
    port = free_port()
    command = [BINARY, "--data", str(directory / "data"), "--runs", str(directory / "runs"),
               "--web", str(directory / "web"), "--port", str(port), *extra]
    clean = {key: value for key, value in os.environ.items() if not key.startswith("STUDIO_")}
    process = subprocess.Popen(command, env={**clean, **(environment or {})},
                               stderr=subprocess.PIPE, text=True)
    base = f"http://127.0.0.1:{port}"
    try:
        wait_until_ready(base, process)
        yield base
    finally:
        process.terminate()
        process.wait(timeout=10)
        process.stderr.close()


FAKE_ETL = """#!/usr/bin/env python3
import json, os, sys
if any(name.startswith("STUDIO_") for name in os.environ):
    sys.exit(9)
mode = open(sys.argv[2]).read()
if mode == "ok":
    print(json.dumps({"rows": 10, "rejected": 0, "filtered": 1}))
    sys.exit(0)
if mode == "rejects":
    print(json.dumps({"rows": 8, "rejected": 2}))
    sys.exit(3)
sys.stderr.write("E_PIPELINE: check config\\n")
sys.exit(1)
"""


def run_plan(directory, mode, etl, plan=None):
    plan = plan or f"{directory}/{mode}.json"
    Path(plan).write_text(mode)
    command = [BINARY, "run", plan, "--data", str(directory / "data"), "--etl", str(etl)]
    environment = {**os.environ, "STUDIO_TOKEN": "synthetic-token"}
    return subprocess.run(command, env=environment, capture_output=True, text=True, timeout=30)


def make_fixture(directory):
    (directory / "data").mkdir()
    (directory / "web").mkdir()
    (directory / "web" / "index.html").write_text("<title>Blood Studio</title>")
    (directory / "web" / "app.js").write_text("export {}")
    (directory / "secret.js").write_text("outside")
    (directory / "runs" / "nightly").mkdir(parents=True)
    database = sqlite3.connect(directory / "data" / "shop.db")
    database.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY, city TEXT, made TEXT, amount INTEGER, note TEXT)")
    database.executemany("INSERT INTO orders VALUES(?,?,?,?,?)", [
        (1, "Hanoi", "2026-01-05", 10, None),
        (2, "Hanoi", "2026-02-07", 30, ""),
        (3, "Hue", "2026-02-09", 5, "<b>x</b>"),
    ])
    database.commit()
    database.close()
    state = {"version": 2, "rows": 3, "rejected": 1, "filtered": 0, "parts": 1, "complete": True}
    (directory / "runs" / "nightly" / "manifest.json").write_text(json.dumps(state))
    (directory / "runs" / "nightly" / "reject-0.jsonl").write_text('{"record":2}\n')


def make_wide_rows(path):
    database = sqlite3.connect(path)
    database.execute("CREATE TABLE notes(note TEXT)")
    database.executemany("INSERT INTO notes VALUES(?)", [("x" * 2_000_000,)] * 3)
    database.commit()
    database.close()


class StudioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.directory = Path(cls.folder.name)
        make_fixture(cls.directory)
        cls.server = studio(cls.directory)
        cls.base = cls.server.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.server.__exit__(None, None, None)
        cls.folder.cleanup()

    def get(self, path):
        return call(self.base, "GET", path)

    def post(self, path, body, headers=None):
        return call(self.base, "POST", path, body, headers)

    def create(self, kind, name, body):
        status, made = self.post(f"/api/objects/{kind}", {"name": name, "body": body})
        self.assertEqual(200, status, made)
        return made["id"]

    def test_lists_databases_tables_and_columns(self):
        self.assertEqual((200, ["shop.db"]), self.get("/api/databases"))
        status, tables = self.get("/api/databases/shop.db")
        self.assertEqual([["orders", "table"]], tables["rows"], tables)
        status, info = self.post("/api/table-info", {"database": "shop.db", "table": "orders"})
        self.assertEqual(["id", "city", "made", "amount", "note"], info["columns"], info)

    def test_query_keeps_null_empty_and_markup_distinct(self):
        status, result = self.post("/api/query", {"database": "shop.db", "sql": "SELECT note FROM orders ORDER BY id"})
        self.assertEqual(200, status, result)
        self.assertEqual([[None], [""], ["<b>x</b>"]], result["rows"])

    def test_query_truncates_at_the_row_limit(self):
        status, result = self.post("/api/query", {"database": "shop.db", "sql": "SELECT id FROM orders", "limit": 2})
        self.assertEqual((200, 2, True), (status, len(result["rows"]), result["truncated"]), result)

    def test_query_cannot_change_data(self):
        database = self.directory / "data" / "shop.db"
        before = database.read_bytes()
        for sql in ["DELETE FROM orders", "DROP TABLE orders", "UPDATE orders SET amount = 0",
                    "INSERT INTO orders(id) VALUES(9)", "CREATE TABLE extra(x)", "VACUUM",
                    "SELECT 1; DELETE FROM orders", "ATTACH 'x.db' AS x",
                    "PRAGMA user_version = 7", "PRAGMA journal_mode = WAL"]:
            self.post("/api/query", {"database": "shop.db", "sql": sql})
            self.assertEqual(before, database.read_bytes(), sql)
        for sql in ["DELETE FROM orders", "DROP TABLE orders", "UPDATE orders SET amount = 0",
                    "INSERT INTO orders(id) VALUES(9)", "CREATE TABLE extra(x)", "VACUUM",
                    "SELECT 1; DELETE FROM orders", "ATTACH 'x.db' AS x"]:
            status, result = self.post("/api/query", {"database": "shop.db", "sql": sql})
            self.assertGreaterEqual(status, 400, f"{sql}: {result}")
        self.assertFalse((self.directory / "data" / "x.db").exists())
        status, result = self.post("/api/query", {"database": "shop.db", "sql": "SELECT SUM(amount) FROM orders"})
        self.assertEqual([[45]], result["rows"], result)

    def test_database_names_cannot_escape_the_data_folder(self):
        for name in ["../shop.db", ".studio.db", "missing.db"]:
            status, result = self.post("/api/query", {"database": name, "sql": "SELECT 1"})
            self.assertIn(status, (400, 404), result)

    def test_chart_data_from_saved_dataset_and_chart(self):
        dataset = self.create("dataset", "Orders", {
            "database": "shop.db", "table": "orders",
            "columns": [{"name": "double", "expression": "amount * 2"}],
            "metrics": [{"label": "Total", "expression": "SUM(amount)"}]})
        chart = self.create("chart", "By city", {
            "dataset": dataset, "viz": "bar", "dimensions": ["city"],
            "metrics": [{"saved": "Total"}, {"agg": "sum", "column": "double", "label": "Twice"}]})
        status, result = self.post("/api/chart-data", {"chart": chart})
        self.assertEqual(200, status, result)
        self.assertEqual(["city", "Total", "Twice"], result["columns"])
        self.assertEqual([["Hanoi", 40, 80], ["Hue", 5, 10]], result["rows"])
        status, result = self.post("/api/chart-data", {
            "chart": chart, "filters": [{"column": "city", "op": "in", "value": ["Hue"]}]})
        self.assertEqual([["Hue", 5, 10]], result["rows"], result)
        status, values = self.post("/api/dataset-data", {"dataset": dataset, "column": "city"})
        self.assertEqual([["Hanoi"], ["Hue"]], values["rows"], values)

    def test_time_grain_and_injection_in_filter_values(self):
        dataset = self.create("dataset", "Timed", {"database": "shop.db", "table": "orders"})
        spec = {"dataset": dataset, "time": {"column": "made", "grain": "month"},
                "metrics": [{"agg": "count"}]}
        status, result = self.post("/api/chart-data", {"spec": spec})
        self.assertEqual([["2026-01", 1], ["2026-02", 2]], result["rows"], result)
        spec["filters"] = [{"column": "city", "op": "eq", "value": "x' OR '1'='1"}]
        status, result = self.post("/api/chart-data", {"spec": spec})
        self.assertEqual([], result["rows"], result)
        spec["filters"] = [{"column": "nope", "op": "eq", "value": "nope"}]
        status, result = self.post("/api/chart-data", {"spec": spec})
        self.assertEqual(400, status, result)

    def test_objects_can_be_updated_and_deleted(self):
        identifier = self.create("query", "One", {"sql": "SELECT 1"})
        path = f"/api/objects/query/{identifier}"
        status, result = call(self.base, "PUT", path, {"name": "Two", "body": {"sql": "SELECT 2"}})
        self.assertEqual(200, status, result)
        self.assertEqual("Two", self.get(path)[1]["name"])
        self.assertEqual(200, call(self.base, "DELETE", path)[0])
        self.assertEqual(404, self.get(path)[0])
        self.assertEqual(404, self.get("/api/objects/secrets")[0])

    def test_csv_upload_keeps_codes_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            make_fixture(directory)
            with studio(directory) as base:
                self.check_upload(base)

    def check_upload(self, base):
        headers = {"Content-Type": "text/csv"}
        text = 'code,qty,name\n001,2,"a,b"\n002,,""\n'.encode()
        status, result = call(base, "POST", "/api/databases/new.db/stores", text, headers)
        self.assertEqual((200, 2), (status, result.get("rows")), result)
        status, result = call(base, "POST", "/api/query", {"database": "new.db", "sql": "SELECT code, qty, name FROM stores ORDER BY code"})
        self.assertEqual([["001", 2, "a,b"], ["002", None, ""]], result["rows"], result)
        status, result = call(base, "POST", "/api/databases/new.db/stores", text, headers)
        self.assertEqual((409, "E_EXISTS"), (status, result.get("code")), result)

    def test_tsv_and_json_lines_upload(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            make_fixture(directory)
            with studio(directory) as base:
                self.check_tsv(base)
                self.check_json_lines(base)

    def check_tsv(self, base):
        headers = {"Content-Type": "text/tab-separated-values"}
        text = "code\tnote\n007\ta,b\n".encode()
        status, result = call(base, "POST", "/api/databases/new.db/tabbed/tsv", text, headers)
        self.assertEqual((200, 1), (status, result.get("rows")), result)
        query = {"database": "new.db", "sql": "SELECT code, note FROM tabbed"}
        self.assertEqual([["007", "a,b"]], call(base, "POST", "/api/query", query)[1]["rows"])

    def check_json_lines(self, base):
        headers = {"Content-Type": "application/x-ndjson"}
        text = (b'{"id":1,"name":"","flag":true,"big":0.12345678901234567}\n'
                b'{"id":2,"name":null,"flag":false,"big":1}\n')
        status, result = call(base, "POST", "/api/databases/new.db/lines/jsonl", text, headers)
        self.assertEqual((200, 2), (status, result.get("rows")), result)
        query = {"database": "new.db", "sql": "SELECT id, name, flag, big FROM lines ORDER BY id"}
        rows = call(base, "POST", "/api/query", query)[1]["rows"]
        self.assertEqual([[1, "", "true", "0.12345678901234567"], [2, None, "false", "1"]], rows)
        status, result = call(base, "POST", "/api/databases/new.db/mixed/jsonl",
                              b'{"id":1}\n{"id":"1"}\n', headers)
        self.assertEqual((400, "E_JSONL"), (status, result.get("code")), result)

    def test_history_records_queries(self):
        self.post("/api/query", {"database": "shop.db", "sql": "SELECT 'remember'"})
        status, history = self.get("/api/history")
        self.assertEqual("SELECT 'remember'", history[0]["sql"], history)

    def test_runs_and_rejects(self):
        status, runs = self.get("/api/runs")
        self.assertEqual(("nightly", "pipeline", 3), (runs[0]["name"], runs[0]["kind"], runs[0]["state"]["rows"]), runs)
        status, rejects = self.post("/api/run-rejects", {"name": "nightly"})
        self.assertEqual(['{"record":2}'], rejects["rejects"], rejects)
        self.assertEqual(404, self.post("/api/run-rejects", {"name": ".."})[0])

    def test_refuses_foreign_hosts_origins_and_form_posts(self):
        self.assertEqual(403, call(self.base, "GET", "/api/me", headers={"Host": "evil.example"})[0])
        body = {"database": "shop.db", "sql": "SELECT 1"}
        self.assertEqual(403, self.post("/api/query", body, {"Origin": "http://evil.example"})[0])
        self.assertEqual(415, self.post("/api/query", b"{}", {"Content-Type": "text/plain"})[0])

    def test_serves_only_web_assets(self):
        self.assertIn("Blood Studio", self.get("/")[1])
        self.assertEqual(200, self.get("/assets/app.js")[0])
        self.assertEqual(404, self.get("/assets/secret.js")[0])
        self.assertEqual(400, self.get("/assets/..%2fsecret.js")[0])


class ByteLimitTest(unittest.TestCase):
    def test_result_never_exceeds_the_byte_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            make_fixture(directory)
            make_wide_rows(directory / "data" / "wide.db")
            with studio(directory) as base:
                self.check_rows(base, "SELECT note FROM notes", 2)
                self.check_rows(base, "SELECT note || note || note FROM notes", 0)

    def check_rows(self, base, sql, expected):
        status, result = call(base, "POST", "/api/query", {"database": "wide.db", "sql": sql})
        self.assertEqual(200, status, result)
        self.assertEqual((expected, True), (len(result["rows"]), result["truncated"]))

    def test_run_list_over_the_byte_limit_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            make_fixture(directory)
            state = json.dumps({"pad": "x" * 65_000})
            for index in range(70):
                (directory / "runs" / f"run-{index}").mkdir()
                (directory / "runs" / f"run-{index}" / "manifest.json").write_text(state)
            with studio(directory) as base:
                status, result = call(base, "GET", "/api/runs")
                self.assertEqual((413, "E_LIMIT"), (status, result.get("code")), result)


class RoleTest(unittest.TestCase):
    def test_viewer_can_read_but_not_query_or_change(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            make_fixture(directory)
            tokens = {"STUDIO_TOKEN": "admin-secret", "STUDIO_VIEWER_TOKEN": "view-secret"}
            with studio(directory, environment=tokens) as base:
                self.check_roles(base)

    def check_roles(self, base):
        admin = {"Authorization": "Bearer admin-secret"}
        viewer = {"Authorization": "Bearer view-secret"}
        self.assertEqual(401, call(base, "GET", "/api/me")[0])
        self.assertEqual("viewer", call(base, "GET", "/api/me", headers=viewer)[1]["role"])
        query = {"database": "shop.db", "sql": "SELECT 1"}
        self.assertEqual(403, call(base, "POST", "/api/query", query, viewer)[0])
        self.assertEqual(200, call(base, "POST", "/api/query", query, admin)[0])
        spec = {"spec": {"dataset": 1}}
        self.assertEqual(403, call(base, "POST", "/api/chart-data", spec, viewer)[0])
        created = {"name": "x", "body": {}}
        self.assertEqual(403, call(base, "POST", "/api/objects/dashboard", created, viewer)[0])
        self.assertEqual(200, call(base, "GET", "/api/objects/dashboard", headers=viewer)[0])
        self.assertEqual(403, call(base, "GET", "/api/objects/query", headers=viewer)[0])
        self.assertEqual(403, call(base, "GET", "/api/databases", headers=viewer)[0])


class PipelineRunTest(unittest.TestCase):
    def test_runs_are_recorded_with_their_outcome(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            make_fixture(directory)
            etl = directory / "fake-etl"
            etl.write_text(FAKE_ETL)
            etl.chmod(0o755)
            self.check_exit_codes(directory, etl)
            with studio(directory) as base:
                status, result = call(base, "GET", "/api/pipeline-runs")
            self.assertEqual(200, status, result)
            self.check_record(result)

    def test_alerts_clear_and_runs_compare(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            make_fixture(directory)
            etl = directory / "fake-etl"
            etl.write_text(FAKE_ETL)
            etl.chmod(0o755)
            with studio(directory) as base:
                self.check_alerts(directory, etl, base)
                self.check_comparison(directory, etl, base)

    def check_alerts(self, directory, etl, base):
        plan = f"{directory}/nightly.json"
        run_plan(directory, "broken", etl, plan)
        run_plan(directory, "broken", etl, f"{directory}/./nightly.json")
        alerts = call(base, "GET", "/api/pipeline-alerts")[1]
        self.assertEqual([(plan, 2, 2)], [(a["plan"], a["failures"], a["runId"]) for a in alerts], alerts)
        run_plan(directory, "ok", etl, plan)
        self.assertEqual((200, []), call(base, "GET", "/api/pipeline-alerts"))

    def check_comparison(self, directory, etl, base):
        run_plan(directory, "rejects", etl)
        status, result = call(base, "GET", "/api/pipeline-runs/3/against/4")
        self.assertEqual(200, status, result)
        self.assertEqual((False, -2, 2), (result["samePlan"], result["change"]["rows"],
                                          result["change"]["rejected"]))
        self.assertIsNone(result["change"]["filtered"])
        self.assertEqual((3, 4), (result["first"]["id"], result["second"]["id"]))
        for missing in ("/api/pipeline-runs/3/against/99", "/api/pipeline-runs/x/against/3"):
            self.assertEqual(404, call(base, "GET", missing)[0], missing)

    def check_exit_codes(self, directory, etl):
        for mode, expected in (("ok", 0), ("rejects", 3), ("broken", 1)):
            finished = run_plan(directory, mode, etl)
            self.assertEqual(expected, finished.returncode, finished.stderr)
        missing = run_plan(directory, "ok", directory / "absent-etl")
        self.assertEqual(1, missing.returncode, missing.stderr)

    def check_record(self, result):
        summary = {"total": 4, "succeeded": 1, "rejected": 1, "failed": 2, "running": 0}
        self.assertEqual(summary, result["summary"])
        unstarted, broken, rejects, ok = result["runs"]
        self.assertEqual((10, 0, 1), (ok["rows"], ok["rejected"], ok["filtered"]))
        self.assertEqual((8, 2, None), (rejects["rows"], rejects["rejected"], rejects["filtered"]))
        self.assertEqual((1, None), (broken["exitCode"], broken["rows"]))
        self.assertIn("E_PIPELINE", broken["error"])
        self.assertEqual((None, None), (unstarted["exitCode"], unstarted["durationMs"]))
        self.assertIn("E_START", unstarted["error"])


if __name__ == "__main__":
    if not Path(BINARY).is_file():
        sys.exit(f"Build the binary first: blood build --release -o {BINARY}")
    unittest.main()
