from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CatalogItem:
    name: str
    url: str
    test_type: str
    category: str
    summary: str
    description: str
    keywords: list[str]

    @property
    def searchable_text(self) -> str:
        fields = [
            self.name,
            self.category,
            self.summary,
            self.description,
            " ".join(self.keywords),
        ]
        return " ".join(fields).lower()


def load_catalog() -> list[CatalogItem]:
    data_path = Path(__file__).resolve().parent.parent / "data" / "catalog.json"
    raw_items = json.loads(data_path.read_text())
    return [CatalogItem(**item) for item in raw_items]
