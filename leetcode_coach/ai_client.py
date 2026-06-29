from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from .analyzer import Analysis, Finding, analyze_code
from .settings import load_settings


ROOT = Path(__file__).resolve().parent.parent


def _windows_system_proxy() -> str:
    """Return the current user's Windows proxy without exposing credentials."""
    if os.name != "nt":
        return ""
    try:
        import winreg

        path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            enabled = int(winreg.QueryValueEx(key, "ProxyEnable")[0])
            value = str(winreg.QueryValueEx(key, "ProxyServer")[0]).strip()
        if not enabled or not value:
            return ""
        if ";" in value:
            parts = dict(
                item.split("=", 1) for item in value.split(";") if "=" in item
            )
            value = parts.get("https") or parts.get("http") or ""
        if value and "://" not in value:
            value = f"http://{value}"
        return value
    except (OSError, ValueError):
        return ""


def _json_from_text(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("模型没有返回 JSON")
    return json.loads(match.group(0))


def _request_with_curl(url: str, api_key: str, body: bytes, timeout: float, proxy: str) -> dict:
    """Fallback for Windows environments that block Python socket access."""
    command = [
        "curl.exe", "--silent", "--show-error", "--fail-with-body",
        "--max-time", str(int(timeout)), "-X", "POST", url,
        "-H", "Content-Type: application/json",
        "-H", f"Authorization: Bearer {api_key}",
        "--data-binary", "@-",
    ]
    if proxy:
        command[1:1] = ["--proxy", proxy]
    completed = subprocess.run(command, input=body, capture_output=True, timeout=timeout + 5)
    output = completed.stdout.decode("utf-8", errors="replace")
    if completed.returncode:
        error = completed.stderr.decode("utf-8", errors="replace")
        raise RuntimeError(f"curl 请求失败：{error or output}")
    return json.loads(output)


def _to_analysis(payload: dict, code: str, local: Analysis, model: str) -> Analysis:
    data = _json_from_text(payload["choices"][0]["message"]["content"])
    findings = [
        Finding(
            int(item.get("line", 1)),
            str(item.get("level", "info")),
            str(item.get("title", "建议")),
            str(item.get("detail", "")),
            str(item.get("complexity", "")),
        )
        for item in data.get("findings", [])
    ]
    optimized = str(data.get("optimized_code", code))
    if not optimized.strip():
        optimized = code
    return Analysis(
        str(data.get("time_complexity", local.time_complexity)),
        str(data.get("space_complexity", local.space_complexity)),
        str(data.get("summary", local.summary)),
        findings or local.findings,
        optimized,
        f"DeepSeek AI · {model}",
    )


def analyze_with_ai(problem: str, code: str) -> Analysis:
    config = load_settings()

    base_url = os.getenv("LC_COACH_AI_BASE_URL", str(config.get("base_url", ""))).rstrip("/")
    api_key = os.getenv("LC_COACH_AI_KEY", str(config.get("api_key", ""))).strip()
    model = os.getenv("LC_COACH_AI_MODEL", str(config.get("model", ""))).strip()
    local = analyze_code(code)
    if not (base_url and api_key and model):
        local.summary += " 未配置 DeepSeek API Key，当前使用本地分析。"
        return local

    try:
        template = (ROOT / "prompts" / "minimal_optimization.txt").read_text(encoding="utf-8")
    except OSError:
        template = "根据原题分析用户代码，只做最小修改。\n原题：{{problem}}\n代码：{{code}}"
    prompt = template.replace("{{problem}}", problem[:10000]).replace("{{code}}", code)
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": "严格遵循最小修改分析模板。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": float(config.get("temperature", 0.1)),
    }, ensure_ascii=False).encode("utf-8")
    url = f"{base_url}/chat/completions"
    timeout = float(config.get("timeout_seconds", 60))
    configured_proxy = str(config.get("proxy", "")).strip()
    proxy = configured_proxy or _windows_system_proxy()
    request = urllib.request.Request(
        url, data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "LeetCode-Coach/0.3",
        },
        method="POST",
    )
    try:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
            if proxy else urllib.request.ProxyHandler()
        )
        with opener.open(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return _to_analysis(payload, code, local, model)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        local.summary += f" DeepSeek 返回 HTTP {exc.code}，已使用本地结果：{detail}"
    except urllib.error.URLError as exc:
        if "10013" in str(exc.reason):
            try:
                payload = _request_with_curl(url, api_key, body, timeout, proxy)
                return _to_analysis(payload, code, local, model)
            except Exception as curl_exc:
                proxy_note = (
                    f"已尝试系统代理 {proxy}。" if proxy
                    else "未检测到 Windows 系统代理；请在 deepseek.json 的 proxy 中填写本地代理地址。"
                )
                local.summary += (
                    f" Python 联网被拦截，curl 备用请求也失败：{curl_exc} "
                    f"{proxy_note}"
                )
        else:
            local.summary += f" AI 网络请求失败，已使用本地结果：{exc.reason}"
    except Exception as exc:
        local.summary += f" AI 响应解析失败，已使用本地结果：{exc}"
    return local
