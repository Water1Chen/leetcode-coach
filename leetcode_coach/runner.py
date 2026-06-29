from __future__ import annotations

import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass
class RunResult:
    output: str
    returncode: int
    timed_out: bool = False


def run_python(code: str, stdin: str = "", timeout: float = 3.0) -> RunResult:
    """Run code in a separate, time-limited process.

    This is process isolation, not a hardened security sandbox. It is intended
    for code written by the local user.
    """
    with tempfile.TemporaryDirectory(prefix="leetcode_coach_") as folder:
        script = Path(folder) / "solution.py"
        script.write_text(code, encoding="utf-8")
        try:
            completed = subprocess.run(
                [sys.executable, "-I", str(script)],
                input=stdin,
                text=True,
                capture_output=True,
                timeout=timeout,
                cwd=folder,
            )
            output = completed.stdout
            if completed.stderr:
                output += ("\n" if output else "") + completed.stderr
            return RunResult(output or "程序执行完成（无输出）。", completed.returncode)
        except subprocess.TimeoutExpired as exc:
            partial = (exc.stdout or b"")
            if isinstance(partial, bytes):
                partial = partial.decode("utf-8", errors="replace")
            return RunResult(f"{partial}\n运行超过 {timeout:g} 秒，已终止。".strip(), -1, True)
