from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .schemas import Mode


@dataclass(frozen=True)
class PolicyConfig:
    version: str
    default_mask_char: str
    mode_defaults: dict[str, dict[str, Any]]
    label_thresholds: dict[str, dict[str, float]]

    def threshold_for(self, mode: Mode, label: str) -> float:
        mode_thresholds = self.label_thresholds.get(mode, {})
        if label in mode_thresholds:
            return float(mode_thresholds[label])
        return float(self.mode_defaults[mode]["default_threshold"])

    def action_for(self, mode: Mode) -> str:
        return str(self.mode_defaults[mode]["action"])


def load_policy(path: str | Path) -> PolicyConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return PolicyConfig(
        version=data["version"],
        default_mask_char=data.get("default_mask_char", "*"),
        mode_defaults=data["mode_defaults"],
        label_thresholds=data.get("label_thresholds", {}),
    )
