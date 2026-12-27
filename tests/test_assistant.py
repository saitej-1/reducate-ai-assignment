"""Run: python -m unittest discover tests   (needs no model and no network)"""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import assistant as a
import evaluate as e


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chunks = a.load_chunks()

    def test_document_is_long_enough_and_pages_are_exact(self):
        self.assertGreaterEqual(max(c["page"] for c in self.chunks), 40)
        self.assertTrue(any(c["page"] == 15 and "is kept as 163" in c["text"] for c in self.chunks))

    def test_chunks_overlap_and_lose_no_words(self):
        text = " ".join(f"w{i}" for i in range(500))
        got = a.chunk_page(text, 1)
        self.assertEqual({w for c in got for w in c["text"].split()}, set(text.split()))

    def test_keyword_search_finds_the_right_page(self):
        top = a.retrieve("total number of credits proposed for the four-year B.Tech", self.chunks, "keyword")
        self.assertIn(15, [c["page"] for c in top])

    def test_only_real_passages_can_be_cited(self):
        ps = [{"page": 15, "text": ""}, {"page": 20, "text": ""}]
        self.assertEqual(a.cited_pages("163 credits [1].", ps), [15])
        self.assertEqual(a.cited_pages("Both [1, 2]", ps), [15, 20])
        self.assertEqual(a.cited_pages("Invented [9]", ps), [])

    def test_excerpt_shows_the_evidence_not_the_start(self):
        text = "filler " * 100 + "the internship lasts 4 weeks " + "filler " * 60
        self.assertIn("internship lasts 4 weeks", a.excerpt(text, "How long is the internship? 4 weeks"))

    def test_table_reader_matches_the_printed_totals(self):
        tables = a.table_chunks([p.extract_text() or "" for p in __import__("pypdf").PdfReader(a.PDF).pages])
        self.assertEqual(len(tables), 9)  # eight semesters and one summary
        for t in tables[:8]:
            rows, total = t["text"].split(". Total for ")
            credits = [float(r.rsplit(", ", 1)[1].split()[0]) for r in rows.split("; ")]
            self.assertEqual(sum(credits), float(total.split(": ")[1].split()[0]), t["text"])
        self.assertIn("Most credits: Semester III: 27.5 credits (page 25)", tables[8]["text"])
        self.assertEqual(a.table_chunks(["no tables here"]), [])

    def test_refusal_is_recognised(self):
        self.assertTrue(a.is_refusal("NOT IN DOCUMENT."))
        self.assertFalse(a.is_refusal("163 credits [1]"))

    def test_model_address_is_this_machine(self):
        self.assertTrue(a.OLLAMA.startswith("http://127.0.0.1:"))

    def test_overlong_question_is_refused_before_the_model_sees_it(self):
        with self.assertRaises(SystemExit):
            a.ask("credits " * 6000, self.chunks)

    def test_system_proxy_is_ignored(self):
        """A proxy would see the question, so local requests must skip it."""
        import http.server, threading
        from unittest import mock

        class Echo(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))  # unread data makes the reply fail at random
                self.send_response(200); self.end_headers(); self.wfile.write(b'{"ok": true}')
            log_message = lambda *_: None
        srv = http.server.HTTPServer(("127.0.0.1", 0), Echo)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        with mock.patch.dict("os.environ", {"http_proxy": "http://127.0.0.1:9"}), mock.patch.object(a, "OLLAMA", f"http://127.0.0.1:{srv.server_port}"):
            self.assertEqual(a.call("/x", {}, 5), {"ok": True})
        srv.shutdown(); srv.server_close()

    def test_question_set_shape_and_gold_evidence(self):
        qs = e.load_questions()
        self.assertEqual([sum(q["type"] == t for q in qs) for t in ("easy", "hard", "unanswerable")], [10, 10, 5])
        pages = {}
        for c in self.chunks:
            pages[c["page"]] = pages.get(c["page"], "") + " " + c["text"]
        for q in qs:
            for page, quote in q["evidence"]:
                self.assertIn(quote.lower(), pages[page].lower(), f"Q{q['id']} p{page}")

    def test_auto_grader(self):
        q = {"type": "easy", "must": [["163"]], "evidence": [[15, "x"]]}
        self.assertTrue(e.grade(q, {"refused": False, "answer": "It is 163 [1]", "pages": [15]})["correct"])
        self.assertFalse(e.grade(q, {"refused": False, "answer": "It is 1630 [1]", "pages": [15]})["correct"])
        self.assertFalse(e.grade(q, {"refused": True, "answer": "NOT IN DOCUMENT", "pages": []})["correct"])
        u = {"type": "unanswerable", "must": [], "evidence": []}
        self.assertTrue(e.grade(u, {"refused": True, "answer": "NOT IN DOCUMENT", "pages": []})["correct"])
        self.assertTrue(e.grade(u, {"refused": False, "answer": "Rs 5000", "pages": []})["made_up"])


if __name__ == "__main__":
    unittest.main()
