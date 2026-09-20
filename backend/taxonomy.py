import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Taxonomy:
    version: str
    labels: dict[str, dict[str, str]]

    @property
    def label_names(self) -> set[str]:
        return set(self.labels)

    def risk_for(self, label: str) -> str:
        return self.labels.get(label, {}).get("risk", "standard")


def load_taxonomy(path: str | Path) -> Taxonomy:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Taxonomy(version=data["version"], labels=data["labels"])
