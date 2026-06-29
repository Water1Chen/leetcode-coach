from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Problem:
    number: str
    title: str
    path: Path
    markdown: str
    statement: str


def _repair_text(text: str) -> str:
    """Repair the common UTF-8-as-GBK mojibake found in copied repositories."""
    bad = sum(text.count(mark) for mark in ("锛", "銆", "浠", "鐨", "€"))
    if bad < 3:
        return text
    for source in ("gb18030", "latin1"):
        try:
            repaired = text.encode(source).decode("utf-8")
            repaired_bad = sum(repaired.count(mark) for mark in ("锛", "銆", "浠", "鐨", "€"))
            if repaired_bad < bad:
                return repaired
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return text


def _read_markdown(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return _repair_text(raw.decode(encoding))
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _plain_statement(markdown: str, fallback_title: str) -> str:
    lines = markdown.splitlines()
    start = next(
        (i for i, line in enumerate(lines) if re.match(r"^#\s+\d+", line.strip())),
        0,
    )
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if re.match(r"^##\s+(思路|算法|题解|C\+\+|Python|Java|总结)", lines[i].strip()):
            end = i
            break
    selected = lines[start:end]
    cleaned: list[str] = []
    in_code = False
    for line in selected:
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code or line.lstrip().startswith("!["):
            continue
        line = re.sub(r"!\[([^\]]*)\]\([^)]+\)", "", line)
        line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = re.sub(r"^\s*[-*]\s+", "• ", line)
        cleaned.append(line.rstrip())
    text = "\n".join(cleaned).strip()
    return text or fallback_title


def load_problems(folder: Path) -> list[Problem]:
    problems: list[Problem] = []
    patterns = (
        re.compile(r"^(?P<number>\d{4})\.(?P<title>.+)\.md$"),
        re.compile(r"^(?P<number>剑指Offer[\d-]+)\.(?P<title>.+)\.md$"),
        re.compile(r"^(?P<number>面试题[\d.]+)\.(?P<title>.+)\.md$"),
    )
    for path in sorted(folder.glob("*.md")):
        match = next((pattern.match(path.name) for pattern in patterns
                      if pattern.match(path.name)), None)
        if not match:
            continue
        markdown = _read_markdown(path)
        raw_number = match.group("number")
        number = str(int(raw_number)) if raw_number.isdigit() else raw_number
        problems.append(
            Problem(
                number=number,
                title=match.group("title"),
                path=path,
                markdown=markdown,
                statement=_plain_statement(markdown, match.group("title")),
            )
        )
    return problems
