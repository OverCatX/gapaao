# BaanBanchi

A tiered pipeline that turns Thai expense messages such as `ค่าข้าว 50`, `ชานม 2 แก้ว แก้วละ 55` or `รับ เงินเดือน 15000` into structured transactions, plus the harness that measures how accurate, fast and cheap each configuration is.

The question it answers: how many LLM calls can cheaper stages remove before accuracy drops?

## How it works

```mermaid
flowchart LR
    M[Message] --> R[Regex]
    R -- not confident --> C[Cache]
    C -- miss --> V[Vector search]
    V -- not confident --> L[LLM fallback]
    R & C & V & L -- confident --> X[Validate]
    X --> T[Transactions + trace]
```

Each stage returns transactions with a confidence. The pipeline accepts the first stage whose confidence reaches that stage's threshold and whose output passes validation, and records every attempt with its outcome, latency and token usage.

| Stage | Decides when | Cost |
| --- | --- | --- |
| Regex | One clear amount and a known category keyword | Free |
| Cache | The same normalized message was decided before | Free |
| Vector | Labeled neighbours agree on the category | Embedding only |
| LLM | Everything else, with schema-validated output and one retry | Tokens |

## Quick start

```bash
uv sync
uv run bb eval --config configs/e7_offline.yaml --split dev    # no API key needed

export OPENAI_API_KEY=...
uv run bb parse "กาแฟ 2 แก้ว แก้วละ 60" --config configs/e3_tiered.yaml
uv run bb eval --config configs/e3_tiered.yaml --split dev --llm record
uv run bb eval --config configs/e3_tiered.yaml --split dev --llm replay
```

`--llm record` reuses any response already saved in `recordings/<config>.jsonl` and calls the API only for new requests. `--llm replay` reruns from those recordings with no API key and no cost, and stops with an error if a request was never recorded, so anyone can reproduce a run exactly.

## Experiments

| Config | Question |
| --- | --- |
| `e0_llm_only` | Baseline accuracy and cost when every message goes to the LLM |
| `e1_regex_llm` | How much regex covers, and how precisely |
| `e2_regex_cache_llm` | What an exact-match cache saves on repeated messages |
| `e3_tiered` | Whether the vector stage is worth its latency and errors |
| `bb sweep` on `e3_tiered` | Which vector threshold balances accuracy and LLM call rate |
| `e5a_few_shot`, `e5b_json_object` | How prompt style and output mode change validity and accuracy |
| `e6_large_model` | What a larger fallback model buys |
| `e7_offline` | How far the free stages go with no LLM at all |

Selection rule, fixed before looking at results: pick the cheapest config whose record exact match on `dev` is within 1 point of `e0_llm_only`, then score it once on `test`.

```bash
uv run bb sweep --config configs/e3_tiered.yaml --stage vector --values 0.6,0.7,0.8,0.9 --split dev
uv run bb report runs/*/
```

Each run writes `runs/<timestamp>-<config>/` with the config snapshot, a manifest (git commit, split and examples dataset versions, LLM mode), per-message predictions with every stage attempt, `metrics.json` and a Markdown report. In replay mode the report states that LLM latency was replayed rather than measured; `bb bench` replays recorded latency so timing stays realistic.

`bb eval` refuses to score `train`, and `bb sweep` refuses `train` and `test`, so tuning can only happen on `dev`.

## Results

No results yet. The table is generated with `bb report` after the first recorded runs.

## Metrics

| Group | Metrics |
| --- | --- |
| Accuracy | Record exact match, field recall and precision (amount, category, type, item), category macro-F1, confusion matrix, exact match per tag |
| Stages | Coverage and precision per stage, outcome counts |
| Performance | Latency p50 / p95 / p99 per stage and overall, throughput from `bb bench` |
| Cost | LLM call rate, tokens per message, USD per 1,000 messages when `configs/pricing.yaml` lists the model |

Cost is only reported when every model used has a price, so a missing price shows as `n/a` instead of an understated number. Prices change, so the file is not committed with values; create it from the provider's pricing page:

```yaml
as_of: 2026-11-22
chat:
  gpt-4o-mini: {input_per_million: 0.0, output_per_million: 0.0}
embedding:
  text-embedding-3-small: {per_million: 0.0}
```

## Regression gate

CI replays every config that has a committed baseline in `baselines/` and fails if record exact match, amount recall, category recall or category macro-F1 drops by more than 1 point. A baseline stores the split and dataset versions it was measured on, and a comparison against different data is refused rather than silently passed. `e7_offline` is gated from the start; add LLM configs once their recordings exist.

```bash
uv run bb eval --config configs/e3_tiered.yaml --split dev --llm record \
  --save-baseline baselines/e3_tiered.json
git add recordings/e3_tiered.jsonl baselines/e3_tiered.json
```

## Data

`data/gold` holds a small seed set (40 train, 30 dev, 30 test) to exercise the harness. It is not large enough to report results from; grow it to 300–500 messages following [docs/labeling.md](docs/labeling.md) before publishing numbers. Refresh the baselines whenever the dataset changes.

`train` feeds the vector index and few-shot examples, `dev` is for tuning and `test` is scored once per final config, so no stage is ever evaluated on its own examples.

## Development

```bash
uv run ruff format && uv run ruff check && uv run mypy && uv run pytest
```

```
src/baanbanchi/
  domain/      Transaction, Category, text normalization
  pipeline/    Stage protocol, tiered pipeline, validation, result trace
  parsing/     Thai amounts and number words, keyword lexicon, item extraction
  stages/      regex, cache, vector, llm
  llm/         client protocol, OpenAI client, record/replay, prompts, output schema
  embedding/   embedder protocol, hashing and OpenAI embedders, vector index
  eval/        dataset, alignment, metrics, pricing, run store, reports, regression
  factory.py   builds a pipeline from a config
  workspace.py loads data, builds pipelines, runs evaluations and benchmarks
  bench.py     concurrent latency and throughput measurement
  cli.py       bb parse | eval | sweep | bench | report
```
