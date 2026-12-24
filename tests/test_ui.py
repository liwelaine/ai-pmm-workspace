"""The browser view must use the real checks, stay local and change nothing."""
import http.client
import json
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ui"))
import app


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server(0)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def ask(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
        c.request(method, path, body, headers)
        r = c.getresponse()
        text = r.read().decode()
        c.close()
        return r.status, text

    def check(self, text, audience="external"):
        status, body = self.ask("POST", "/check", json.dumps({"text": text, "audience": audience}), **{"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        return json.loads(body)

    def test_page_shows_every_draft_and_claim(self):
        status, page = self.ask("GET", "/")
        self.assertEqual(status, 200)
        for path in (ROOT / "content/drafts").glob("*.md"):
            self.assertIn(f'"name": "{path.stem}"', page)
        for claim in app.qa.ledger(ROOT):
            self.assertIn(f'"id": "{claim["id"]}"', page)

    def test_check_uses_the_real_rules(self):
        r = self.check("Punchh lacks an API.\n\nBubbakoo's brought back 49% of guests.")
        found = {f["code"]: f for f in r["findings"]}
        self.assertIn("COMPETITOR_ABSENCE", found)
        self.assertEqual(found["NUMBER_UNCITED"]["line"], 3)
        self.assertEqual(found["NUMBER_UNCITED"]["evidence"][0], "BUB-ALL-GUESTS")
        self.assertEqual(self.check("Choose the locations each role can see.")["errors"], 0)

    def test_conflicted_claims_are_never_suggested(self):
        r = self.check("Sonny's BBQ grew loyal guests by 42%.")
        self.assertNotIn("SONNYS-LOYAL-42", [i for f in r["findings"] for i in f["evidence"]])

    def test_bad_requests_are_refused(self):
        self.assertEqual(self.ask("GET", "/", Host="evil.example")[0], 403)
        self.assertEqual(self.ask("GET", "/../knowledge/claims.json")[0], 404)
        self.assertEqual(self.ask("POST", "/check", "text=x", **{"Content-Type": "text/plain"})[0], 400)
        self.assertEqual(self.ask("POST", "/check", "[1]", **{"Content-Type": "application/json"})[0], 400)
        self.assertEqual(self.ask("POST", "/approve", "{}", **{"Content-Type": "application/json"})[0], 400)

    def test_text_cannot_break_out_of_the_page_data(self):
        original = app.page_data
        app.page_data = lambda live: {"x": "</script><script>alert(1)</script>"}
        try:
            self.assertNotIn("<script>alert(1)", app.render(True))
        finally:
            app.page_data = original


if __name__ == "__main__":
    unittest.main()
