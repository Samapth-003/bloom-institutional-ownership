import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from bloom_institutional_ownership import MODULE, VERSION, Record, analyze, run
from bloom_institutional_ownership.runtime import build


class Contract(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "service.db"
        self.rows = json.loads(
            (
                Path(__file__).resolve().parents[1]
                / "bloom_institutional_ownership/sample.json"
            ).read_text()
        )
        self.key = "a" * 40
        self.client = TestClient(
            build(Record, analyze, MODULE, VERSION, self.path, self.key)
        )
        self.auth = {"Authorization": "Bearer " + self.key}
        self.addCleanup(self.client.close)

    def post(self, data):
        return self.client.post("/v1/ingest", headers=self.auth, json=data)

    def test_public_api(self):
        s = run(self.rows)
        self.assertEqual(s, run(list(reversed(self.rows))))
        self.assertEqual(s["IN-0001"]["institutions"], 36)
        self.assertAlmostEqual(s["IN-0001"]["fpi_change"], 0.6)
        self.assertRaises(ValueError, run, [dict(self.rows[0], fpi=90)])

    def test_scope(self):
        self.assertEqual(self.client.get("/healthz").json()["module"], MODULE)
        self.assertEqual(self.client.get("/v1/view").status_code, 401)
        self.assertEqual(
            self.client.post("/v1/ingest", json=self.rows).status_code, 401
        )
        self.assertIn(
            "properties", self.client.get("/v1/schema", headers=self.auth).json()
        )
        with self.assertRaises(ValueError):
            build(Record, analyze, MODULE, VERSION, self.path, self.key, True)

    def test_ingestion_and_replay(self):
        self.assertEqual(self.post(self.rows).json()["changed"], len(self.rows))
        self.assertEqual(self.post(self.rows).json()["changed"], 0)
        result = self.client.get("/v1/view", headers=self.auth).json()
        self.assertEqual(result["summary"], run(self.rows))
        self.assertEqual(result["total"], len(self.rows))
        self.assertTrue(result["records"][0]["at"].endswith("Z"))
        limited = self.client.get(
            "/v1/view?limit=1&entity=" + self.rows[0]["entity"], headers=self.auth
        ).json()
        self.assertEqual(len(limited["records"]), 1)
        self.assertTrue(limited["more"])

    def test_atomic_failure(self):
        a = self.rows[0]
        for extra in [
            dict(at="2026-01-01T12:00"),
            dict(source=" "),
            dict(foo=3),
            dict(source="Conflict"),
        ]:
            self.assertEqual(self.post([a, dict(a, **extra)]).status_code, 422)
        self.assertEqual(
            self.client.get("/v1/view", headers=self.auth).json()["total"], 0
        )
