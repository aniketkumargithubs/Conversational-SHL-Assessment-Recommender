from __future__ import annotations

import json
from pathlib import Path


def main() -> None:
    source = Path(__file__).resolve().parent.parent / "data" / "catalog.json"
    data = json.loads(source.read_text())
    print(f"Catalog entries: {len(data)}")
    for item in data:
        print(f"- {item['name']} [{item['test_type']}]")


if __name__ == "__main__":
    main()
