from __future__ import annotations

import json
import urllib.request


def main() -> None:
    url = "http://127.0.0.1:8000/api/healthdesk/latest"
    with urllib.request.urlopen(url, timeout=10) as resp:
        text = resp.read().decode("utf-8")
    print(json.dumps(json.loads(text), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
