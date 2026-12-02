"""Small local web UI for the assistant.   python app.py [port]"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from assistant import Index, load_passages, answer, CORPUS_DIR

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(HERE, "static", "index.html")
MAX_QUESTION = 500

passages = load_passages()
if not passages:
    sys.exit(f"No corpus found in {CORPUS_DIR}. Run: python build_corpus.py")
index = Index(passages)
topics = len({p["title"] for p in passages})


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(PAGE, "rb") as f:
                self.send(200, f.read(), "text/html")
        elif self.path == "/api/stats":
            self.send(200, {"topics": topics, "passages": len(passages)})
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/ask":
            return self.send(404, {"error": "not found"})
        try:
            size = int(self.headers.get("Content-Length", 0))
            question = json.loads(self.rfile.read(size))["question"]
        except (ValueError, KeyError, TypeError):
            return self.send(400, {"error": "send JSON like {\"question\": \"...\"}"})
        question = str(question).strip()[:MAX_QUESTION]
        if not question:
            return self.send(400, {"error": "empty question"})
        self.send(200, answer(index, question))

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"Loaded {topics} topics, {len(passages)} passages.")
    print(f"Open http://127.0.0.1:{port}  (Ctrl+C to stop)")
    try:
        ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
    except KeyboardInterrupt:
        pass