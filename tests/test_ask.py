"""Tests for bin/ask.py (standard library only)."""
import importlib.util
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("ask", ROOT / "bin" / "ask.py")
ask = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ask)


class HtmlToText(unittest.TestCase):
    def test_drops_scripts_and_keeps_headings_and_code(self):
        html = ("<html><head><script>var x=1;</script></head><body>"
                "<h2>Title</h2><p>Hello <b>world</b></p>"
                "<pre><code>ls -l</code></pre></body></html>")
        text = ask.html_to_text(html)
        self.assertNotIn("var x", text)
        self.assertIn("## Title", text)
        self.assertIn("Hello world", text)
        self.assertIn("```\nls -l\n```", text)


class ReadFiles(unittest.TestCase):
    def test_glob_and_labels(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.md").write_text("alpha")
            Path(d, "b.md").write_text("beta")
            out = ask.read_files([os.path.join(d, "*.md")])
        self.assertIn("alpha", out)
        self.assertIn("beta", out)
        self.assertLess(out.index("a.md"), out.index("b.md"))


class Headers(unittest.TestCase):
    def test_key_from_environment(self):
        os.environ["LLAMA_API_KEY"] = "k123"
        try:
            self.assertEqual(ask.headers()["Authorization"], "Bearer k123")
        finally:
            del os.environ["LLAMA_API_KEY"]

    def test_no_key_no_header(self):
        os.environ.pop("LLAMA_API_KEY", None)
        self.assertNotIn("Authorization", ask.headers())


class EndToEnd(unittest.TestCase):
    """Runs main() against a fake OpenAI-compatible endpoint."""

    def test_question_is_sent_first_and_last_and_answer_printed(self):
        seen = {}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                seen["payload"] = json.loads(body)
                seen["auth"] = self.headers.get("Authorization")
                data = json.dumps({"choices": [{"message": {"content": "the answer"}}],
                                   "usage": {"prompt_tokens": 5, "completion_tokens": 2}}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass

        srv = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as d:
                f = Path(d, "evidence.txt")
                f.write_text("disk full on /var")
                argv = ["ask.py", "--endpoint",
                        f"http://127.0.0.1:{srv.server_port}/v1/chat/completions",
                        "-m", "test-model", "-f", str(f), "why", "is", "it", "down?"]
                old_argv, old_out, old_in = sys.argv, sys.stdout, sys.stdin
                os.environ["LLAMA_API_KEY"] = "k123"
                sys.argv, sys.stdout = argv, io.StringIO()

                class Tty(io.StringIO):
                    def isatty(self):
                        return True
                sys.stdin = Tty()
                try:
                    ask.main()
                    printed = sys.stdout.getvalue()
                finally:
                    sys.argv, sys.stdout, sys.stdin = old_argv, old_out, old_in
                    del os.environ["LLAMA_API_KEY"]
        finally:
            srv.shutdown()
            srv.server_close()

        self.assertEqual(printed.strip(), "the answer")
        self.assertEqual(seen["auth"], "Bearer k123")
        self.assertEqual(seen["payload"]["model"], "test-model")
        user = seen["payload"]["messages"][1]["content"]
        self.assertTrue(user.startswith("=== QUESTION ===\nwhy is it down?"))
        self.assertTrue(user.rstrip().endswith("why is it down?"))
        self.assertIn("disk full on /var", user)


if __name__ == "__main__":
    unittest.main()
