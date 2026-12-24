import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.fetcher import STORE, fetch
from app.agent.orchestrator import execute_research_run
from app.agent.planner import Coverage, requery_gaps, sub_queries
from app.agent.triage import extract_claims_from_spans, find_conflicts, score_source
from app.agent.verify_citations import verify_markdown
from app.db.database import Database
from app.db.repository import ResearchRepository
from app.main import app


class TestResearchAgentPipeline(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.test_db = Database(f"sqlite:///{Path(self.tmpdir.name) / 'test.db'}")
        self.test_db.init_schema()
        self.test_repo = ResearchRepository(self.test_db)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_task1_planner_and_independent_coverage(self):
        qs = sub_queries("What are the lifecycle emissions of LFP vs sodium-ion batteries?", n=5)
        self.assertEqual(len(qs), 5)
        cov = Coverage(qs, need=2)
        # Adding two URLs from the same root domain counts as only 1 independent origin
        self.assertTrue(cov.add(qs[0], "https://www.energy.gov/a"))
        self.assertFalse(cov.add(qs[0], "https://www.energy.gov/b"))
        self.assertIn(qs[0], cov.gaps())
        self.assertTrue(cov.add(qs[0], "https://energy.mit.edu/c"))
        self.assertNotIn(qs[0], cov.gaps())
        refs = requery_gaps("test question", cov.gaps())
        self.assertEqual(len(refs), len(cov.gaps()))

    def test_task2_fetcher_robots_and_spans(self):
        denied = fetch("https://paywalled-energy-insider.com/private/battery-forecast-2026", min_gap=0.0, mode="corpus", respect_rate_limit=False)
        self.assertEqual(denied["status"], "denied by robots.txt")
        self.assertFalse(denied["robots_allowed"])
        self.assertEqual(len(denied["spans"]), 0)

        ok = fetch("https://www.energy.gov/eere/grid-storage/lfp-sodium-lca-2025", min_gap=0.0, mode="corpus", respect_rate_limit=False)
        self.assertEqual(ok["status"], "ok")
        self.assertGreaterEqual(len(ok["spans"]), 1)
        self.assertRegex(ok["spans"][0]["span_id"], r"^[0-9a-f]{10}#\d+$")

    def test_task3_triage_scoring_and_contradictions(self):
        gov = score_source("https://www.energy.gov/report", "2026-01-01")
        spam = score_source("https://batteryhypeblog.com/sodium-kills-lithium-2019", "2019-03-12")
        self.assertFalse(gov["is_dropped"])
        self.assertTrue(spam["is_dropped"])
        self.assertGreater(gov["composite_score"], spam["composite_score"])

        r1 = fetch("https://energy.mit.edu/research/sodium-ion-cycle-life-2026", min_gap=0.0, mode="corpus", respect_rate_limit=False)
        r2 = fetch("https://www.stanford.edu/precourt/storage/sodium-cycle-contradiction-2025", min_gap=0.0, mode="corpus", respect_rate_limit=False)
        claims = extract_claims_from_spans(r1["spans"] + r2["spans"])
        scores = {
            r1["url"]: score_source(r1["url"], r1["published"]),
            r2["url"]: score_source(r2["url"], r2["published"]),
        }
        conflicts = find_conflicts(claims, source_scores=scores, resolution_rule="report_both")
        self.assertGreaterEqual(len(conflicts), 1)
        self.assertIn("cycle", conflicts[0]["issue"].lower())

    def test_task4_end_to_end_and_broken_citation(self):
        run = self.test_repo.create_run(
            question="What are the lifecycle emissions, grid-integration impacts, and recycling economics of utility-scale lithium-ion vs. sodium-ion batteries?",
            mode="corpus",
            resolution_rule="report_both",
            enable_adversarial=True,
        )
        result = execute_research_run(
            run_id=run["id"],
            question=run["question"],
            respect_rate_limit=False,
            repository=self.test_repo,
        )
        self.assertTrue(result["verification"]["passed"])
        self.assertEqual(result["verification"]["failure_count"], 0)
        self.assertGreaterEqual(result["verification"]["total_citations"], 5)

        # Deliberately break a citation
        broken_md = result["brief_md"] + "\n99. Hallucinated claim [deadbeef00#9].\n"
        span_map = {sp["span_id"]: sp for sp in result["spans"]}
        broken_ver = verify_markdown(broken_md, span_store=span_map)
        self.assertFalse(broken_ver["passed"])
        self.assertEqual(broken_ver["failure_count"], 1)

    def test_fastapi_endpoints(self):
        with TestClient(app) as client:
            h = client.get("/api/health")
            self.assertEqual(h.status_code, 200)
            self.assertEqual(h.json()["status"], "ok")

            res = client.post("/api/runs", json={
                "question": "How effective are congestion pricing policies in reducing urban traffic emissions and funding public transit across major cities?",
                "sub_query_count": 5,
                "resolution_rule": "report_both",
                "enable_adversarial": True,
                "mode": "corpus",
            })
            self.assertEqual(res.status_code, 200)
            run_id = res.json()["run_id"]

            detail = client.get(f"/api/runs/{run_id}")
            self.assertEqual(detail.status_code, 200)
            body = detail.json()
            self.assertEqual(body["run"]["status"], "completed")
            self.assertTrue(body["brief"]["verified"])

            broken = client.post(f"/api/runs/{run_id}/verify-broken-demo")
            self.assertEqual(broken.status_code, 200)
            self.assertEqual(broken.json()["exit_code"], 1)


if __name__ == "__main__":
    unittest.main()
