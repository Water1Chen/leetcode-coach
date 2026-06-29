from __future__ import annotations

import json
import mimetypes
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .ai_client import analyze_with_ai
from .analyzer import unified_diff
from .problem_loader import load_problems
from .runner import run_python
from .settings import load_settings, public_settings, save_settings


ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
PROBLEMS = load_problems(ROOT / "problems")
BY_ID = {str(i): problem for i, problem in enumerate(PROBLEMS)}
DRAFT_FILE = ROOT / "user_data" / "drafts.json"
ANALYSIS_FILE = ROOT / "user_data" / "analyses.json"
draft_lock = threading.Lock()
analysis_lock = threading.Lock()


def _drafts() -> dict:
    if not DRAFT_FILE.exists():
        return {}
    try:
        return json.loads(DRAFT_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _save_draft(problem_id: str, code: str) -> None:
    with draft_lock:
        data = _drafts()
        data[problem_id] = code
        DRAFT_FILE.parent.mkdir(exist_ok=True)
        temporary = DRAFT_FILE.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(DRAFT_FILE)


def _analyses() -> dict:
    if not ANALYSIS_FILE.exists():
        return {}
    try:
        return json.loads(ANALYSIS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _write_analyses(data: dict) -> None:
    ANALYSIS_FILE.parent.mkdir(exist_ok=True)
    temporary = ANALYSIS_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(ANALYSIS_FILE)


def _save_analysis(problem_id: str, result: dict) -> None:
    with analysis_lock:
        data = _analyses()
        result["applied"] = False
        data[problem_id] = result
        _write_analyses(data)


def _analysis_action(problem_id: str, action: str) -> None:
    with analysis_lock:
        data = _analyses()
        if action == "clear":
            data.pop(problem_id, None)
        elif action == "apply" and problem_id in data:
            data[problem_id]["applied"] = True
        _write_analyses(data)


class Handler(BaseHTTPRequestHandler):
    server_version = "LeetCodeCoach/0.3.1"

    def log_message(self, fmt: str, *args) -> None:
        print(f"[Web] {self.address_string()} - {fmt % args}")

    def _json(self, data: object, status: int = 200) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _body(self) -> dict:
        size = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(size).decode("utf-8")) if size else {}

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/health":
            return self._json({"ok": True, "version": "0.3.1", "python": True})
        if parsed.path == "/api/settings":
            return self._json(public_settings())
        if parsed.path == "/api/problems":
            return self._json([
                {"id": pid, "number": p.number, "title": p.title}
                for pid, p in BY_ID.items()
            ])
        if parsed.path.startswith("/api/problem/"):
            pid = parsed.path.rsplit("/", 1)[-1]
            problem = BY_ID.get(pid)
            if not problem:
                return self._json({"error": "题目不存在"}, 404)
            return self._json({
                "id": pid, "number": problem.number, "title": problem.title,
                "statement": problem.statement, "draft": _drafts().get(pid, ""),
                "analysis": _analyses().get(pid),
            })
        return self._static(parsed.path)

    def do_POST(self) -> None:
        try:
            data = self._body()
            if self.path == "/api/draft":
                pid, code = str(data.get("problem_id", "")), str(data.get("code", ""))
                if pid not in BY_ID:
                    return self._json({"error": "题目不存在"}, 404)
                _save_draft(pid, code)
                return self._json({"ok": True})
            if self.path == "/api/settings":
                return self._json(save_settings(data))
            if self.path == "/api/run":
                result = run_python(str(data.get("code", "")), str(data.get("stdin", "")))
                return self._json({
                    "output": result.output, "returncode": result.returncode,
                    "timed_out": result.timed_out,
                })
            if self.path == "/api/analyze":
                pid = str(data.get("problem_id", ""))
                code = str(data.get("code", ""))
                problem = BY_ID.get(pid)
                analysis = analyze_with_ai(problem.statement if problem else "", code)
                diff = [{"type": tag, "text": line}
                        for tag, line in unified_diff(code, analysis.optimized_code)]
                result = {
                    "time_complexity": analysis.time_complexity,
                    "space_complexity": analysis.space_complexity,
                    "summary": analysis.summary,
                    "source": analysis.source,
                    "findings": [finding.__dict__ for finding in analysis.findings],
                    "optimized_code": analysis.optimized_code,
                    "diff": diff,
                }
                _save_analysis(pid, result)
                result["applied"] = False
                return self._json(result)
            if self.path == "/api/analysis-action":
                pid = str(data.get("problem_id", ""))
                action = str(data.get("action", ""))
                if pid not in BY_ID or action not in {"apply", "clear"}:
                    return self._json({"error": "无效操作"}, 400)
                _analysis_action(pid, action)
                return self._json({"ok": True})
            self._json({"error": "接口不存在"}, 404)
        except Exception as exc:
            self._json({"error": str(exc)}, 500)

    def _static(self, path: str) -> None:
        relative = "index.html" if path in ("", "/") else path.lstrip("/")
        target = (WEB / relative).resolve()
        if WEB.resolve() not in target.parents and target != WEB.resolve():
            return self._json({"error": "禁止访问"}, 403)
        if not target.is_file():
            return self._json({"error": "文件不存在"}, 404)
        payload = target.read_bytes()
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.end_headers()
        self.wfile.write(payload)


def main() -> None:
    host, port = "127.0.0.1", int(load_settings()["local_port"])
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"LeetCode Coach 已启动：http://{host}:{port}")
    print("按 Ctrl+C 停止服务。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
