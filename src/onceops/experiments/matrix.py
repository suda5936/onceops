"""실험 조합 생성. 조합이 같으면 항상 같은 목록이 나와 중단 후 이어서 실행할 수 있다."""

from pathlib import Path as FilePath

import yaml
from pydantic import BaseModel, ConfigDict

MAIN = ("b0_explore", "b1_rag", "b2_naive_reuse", "onceops")
ABLATION = ("onceops_no_discriminator", "onceops_no_replay")


class Families(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sregym_commit: str | None
    train_app: str
    confusion_groups: dict[str, list[str]]
    families: dict[str, list[str]]

    def problems(self, split: str) -> list[str]:
        """split은 train 또는 eval."""
        if split not in ("train", "eval"):
            raise ValueError(split)
        return [
            f"{family}_{app}"
            for family, apps in self.families.items()
            for app in apps
            if (app == self.train_app) == (split == "train")
        ]


class Trial(BaseModel):
    model_config = ConfigDict(frozen=True)
    condition: str
    problem: str
    repeat: int


def load(path: FilePath) -> Families:
    return Families.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def build(families: Families, repeats: int = 3) -> list[Trial]:
    return [
        Trial(condition=condition, problem=problem, repeat=repeat)
        for condition in (*MAIN, *ABLATION)
        for problem in families.problems("eval")
        for repeat in range(1, repeats + 1)
    ]
