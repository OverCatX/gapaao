import hashlib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from baanbanchi.domain import MAX_AMOUNT_SATANG, Category, Transaction, TransactionType
from baanbanchi.eval.errors import describe_validation_error

VERSION_LENGTH = 12


class DatasetError(ValueError):
    def __init__(self, path: Path, message: str, line: int | None = None) -> None:
        location = f"{path}:{line}" if line is not None else str(path)
        super().__init__(f"{location}: {message}")
        self.path = path
        self.line = line


@dataclass(frozen=True, slots=True)
class GoldExample:
    id: str
    text: str
    transactions: tuple[Transaction, ...]
    tags: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class Dataset:
    name: str
    version: str
    examples: tuple[GoldExample, ...]

    def __len__(self) -> int:
        return len(self.examples)


class _Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


class _GoldTransactionRecord(_Record):
    item: str = Field(min_length=1)
    amount_satang: int = Field(gt=0, le=MAX_AMOUNT_SATANG)
    category: Category
    type: TransactionType

    def to_transaction(self) -> Transaction:
        return Transaction(self.item, self.amount_satang, self.category, self.type)


class _GoldExampleRecord(_Record):
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    transactions: tuple[_GoldTransactionRecord, ...]
    tags: tuple[str, ...] = ()

    def to_example(self) -> GoldExample:
        transactions = tuple(record.to_transaction() for record in self.transactions)
        return GoldExample(self.id, self.text, transactions, frozenset(self.tags))


def load_dataset(path: Path, name: str | None = None) -> Dataset:
    try:
        content = path.read_bytes()
    except OSError as error:
        raise DatasetError(path, f"cannot read dataset: {error.strerror}") from error
    examples = tuple(_parse_examples(path, _decode(path, content)))
    if not examples:
        raise DatasetError(path, "dataset contains no examples")
    return Dataset(name or path.stem, dataset_version(content), examples)


def dataset_version(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()[:VERSION_LENGTH]


def _decode(path: Path, content: bytes) -> str:
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError as error:
        raise DatasetError(path, f"not valid UTF-8: {error}") from error


def _parse_examples(path: Path, content: str) -> Iterator[GoldExample]:
    first_line_of_id: dict[str, int] = {}
    # split("\n") rather than splitlines(): JSON strings may legally contain U+2028.
    for line_number, line in enumerate(content.split("\n"), start=1):
        if not line.strip():
            continue
        example = _parse_line(path, line, line_number)
        if (first_line := first_line_of_id.get(example.id)) is not None:
            message = f"duplicate id {example.id!r} (first seen on line {first_line})"
            raise DatasetError(path, message, line_number)
        first_line_of_id[example.id] = line_number
        yield example


def _parse_line(path: Path, line: str, line_number: int) -> GoldExample:
    try:
        return _GoldExampleRecord.model_validate_json(line).to_example()
    except ValidationError as error:
        raise DatasetError(path, describe_validation_error(error), line_number) from error
