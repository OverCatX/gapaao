from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, ValidationError

from baanbanchi.eval.manifest import DataProvenance, RunManifest
from baanbanchi.eval.metrics import Metrics

JSON_INDENT = 2


class BaselineError(ValueError):
    pass


class BaselineMismatchError(BaselineError):
    pass


class Baseline(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    config_name: str
    data: DataProvenance
    metrics: Metrics

    @classmethod
    def from_run(cls, manifest: RunManifest, metrics: Metrics) -> Self:
        return cls(config_name=manifest.config_name, data=manifest.data, metrics=metrics)

    def require_comparable(self, current: DataProvenance) -> None:
        if differences := self.data.differences(current):
            detail = "; ".join(differences)
            raise BaselineMismatchError(
                f"baseline {self.config_name!r} was scored on different data ({detail}); "
                "re-create it with --save-baseline"
            )


def save_baseline(path: Path, baseline: Baseline) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(baseline.model_dump_json(indent=JSON_INDENT) + "\n", encoding="utf-8")


def load_baseline(path: Path) -> Baseline:
    try:
        return Baseline.model_validate_json(path.read_bytes())
    except OSError as error:
        raise BaselineError(f"{path}: cannot read baseline: {error.strerror}") from error
    except ValidationError as error:
        message = f"{path}: not a baseline file; create one with bb eval --save-baseline"
        raise BaselineError(message) from error
