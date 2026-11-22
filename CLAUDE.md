# BaanBanchi

Tiered pipeline (regex → cache → vector → LLM) that turns Thai expense messages into transactions, plus an evaluation harness. Read `README.md` for the experiment design and `docs/labeling.md` before touching `data/gold`.

## Commands

```bash
uv sync
uv run ruff format && uv run ruff check && uv run mypy && uv run pytest
uv run bb eval --config configs/e7_offline.yaml --split dev
```

All four checks must pass before every commit. Tests never call the network; use fakes that implement the protocols, and `--llm replay` for end-to-end runs.

## Layout

- `domain/` holds plain value objects with no I/O.
- `pipeline/` defines the `Stage` protocol, `TieredPipeline`, validation and the result trace. Stages depend on these ports, never on each other.
- `stages/` implements one class per tier. A new tier is a new `Stage`, a config model in `config.py` and a `match` arm in `factory.py`.
- `llm/` and `embedding/` wrap external APIs behind protocols. Record and replay are decorators around `LLMClient`.
- `eval/` measures runs. It reads pipeline results and never imports `stages/`.
- `cli.py` only parses arguments and prints. Orchestration lives in `workspace.py`.

## Conventions

- Python 3.12, `mypy --strict`, ruff rules from `pyproject.toml`, absolute imports.
- Frozen dataclasses or frozen pydantic models for values; constructor injection for collaborators; no module-level mutable state.
- Money is integer satang. Never use float for amounts.
- Few comments: only where intent is not obvious from names. No boilerplate docstrings.
- Name magic numbers as constants, especially confidence levels and thresholds.
- Never score or tune on `test`; tune on `dev`, take examples from `train`.

## Git

- Conventional commit subjects (`feat:`, `fix:`, `test:`, `docs:`, `build:`, `ci:`, `refactor:`, `chore:`), imperative mood, a body explaining why when it is not obvious.
- No co-author or AI attribution lines in commit messages or PR descriptions.
- One logical change per commit.
