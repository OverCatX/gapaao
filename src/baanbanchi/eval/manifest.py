from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict

from baanbanchi.eval.dataset import Dataset


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DataProvenance(_Frozen):
    split: str
    dataset_version: str
    examples_split: str
    examples_version: str

    @classmethod
    def of(cls, dataset: Dataset, examples: Dataset) -> Self:
        return cls(
            split=dataset.name,
            dataset_version=dataset.version,
            examples_split=examples.name,
            examples_version=examples.version,
        )

    def differences(self, current: "DataProvenance") -> list[str]:
        expected, actual = self.model_dump(), current.model_dump()
        return [
            f"{field} is {actual[field]!r}, expected {expected[field]!r}"
            for field in expected
            if expected[field] != actual[field]
        ]


class RunManifest(_Frozen):
    config_name: str
    data: DataProvenance
    example_count: int
    llm_mode: str
    llm_latency_replayed: bool
    git_sha: str | None
    created_at: datetime
    package_version: str | None
