#!/usr/bin/env python3
"""Quick connectivity check for Zhipu GLM API."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
DEFAULT_MODEL = "glm-4.5-flash"
ROOT = Path(__file__).resolve().parent


def _load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        os.environ.setdefault(key, value)


def main() -> int:
    _load_dotenv(ROOT / ".env")

    api_key = os.environ.get("ZHIPUAI_API_KEY") or os.environ.get("BIGMODEL_API_KEY")
    if not api_key:
        print(
            "Missing API key. Put it in .env as ZHIPUAI_API_KEY=..., or export it:\n"
            '  export ZHIPUAI_API_KEY="your-key"\n'
            "  python test_glm_api.py",
            file=sys.stderr,
        )
        return 1

    model = os.environ.get("GLM_MODEL", DEFAULT_MODEL)
    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": "Reply with exactly: GLM_OK"},
        ],
        "temperature": 0.1,
        "max_tokens": 32,
    }

    request = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    print(f"Calling {API_URL}")
    print(f"Model: {model}")

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        print(f"FAILED: HTTP {exc.code}")
        print(detail)
        return 1
    except urllib.error.URLError as exc:
        print(f"FAILED: network error: {exc.reason}")
        return 1

    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        print("FAILED: unexpected response shape")
        print(json.dumps(body, ensure_ascii=False, indent=2))
        return 1

    print("SUCCESS: API key works")
    print(f"Reply: {content}")
    usage = body.get("usage")
    if usage:
        print(f"Usage: {json.dumps(usage, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
