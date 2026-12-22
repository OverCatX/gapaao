# BaanBanchi

BaanBanchi turns Thai expense messages into structured transactions. It tries cheap rules first and calls an LLM only when the rules are not confident.

**On 144 deliberately difficult messages, this cut LLM calls and tokens by 68% while exact-match accuracy stayed within 1 point of sending everything to the LLM (85.4% vs 86.1%).**

```console
$ uv run bb parse "ชานม 2 แก้ว แก้วละ 55" --config configs/e7_offline.yaml
{
  "decided_by": "regex",
  "transactions": [
    {
      "item": "ชานม",
      "amount_baht": "110.00",
      "category": "food",
      "type": "expense"
    }
  ],
  ...
}
```

## How it works

```mermaid
flowchart LR
    M[Message] --> R[Regex]
    R -- not confident --> C[Cache]
    C -- miss --> V[Vector search]
    V -- not confident --> L[LLM]
    R & C & V & L -- confident --> X[Validate]
    X --> T[Transactions]
```

| Stage | Decides when | Cost |
| --- | --- | --- |
| Regex | There is one clear amount and a known category keyword | Free |
| Cache | The same message was decided before | Free |
| Vector | Similar labeled examples agree on the category | Free with the offline embedder |
| LLM | Nothing cheaper was confident | Tokens |

The first stage that is confident enough and passes validation wins. Every attempt is logged with its outcome, latency and token usage. Stages are switched on and tuned in YAML, so each experiment is one file in `configs/`.

## Run it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). It installs Python 3.12 and the dependencies.

```bash
git clone https://github.com/OverCatX/gapaao.git
cd gapaao
uv sync
```

**Without an API key.** LLM responses are recorded in `recordings/`, so the experiments replay offline:

```bash
uv run bb parse "ค่าข้าว 50" --config configs/e7_offline.yaml
uv run bb eval --config configs/e0_llm_only.yaml --split stress
uv run bb eval --config configs/e1_regex_llm.yaml --split stress
uv run bb report runs/*/
```

**With an OpenAI key,** to parse any message with the full pipeline:

```bash
export OPENAI_API_KEY=...
uv run bb parse "กาแฟ 2 แก้ว แก้วละ 60"
```

Add `--llm record` to `bb eval` to call the API for anything not recorded yet. `uv run bb --help` lists the other commands.

## Results

A message counts as correct only if the item, amount, category and type of every transaction all match the label.

**Stress set: 144 messages** with slang, spelled-out numbers, typos, mixed languages and several items per message.

| Pipeline | Correct | LLM calls | Tokens |
| --- | --- | --- | --- |
| LLM only (`e0`) | 124 (86.1%) | 144 | 80,769 |
| **Regex, then LLM (`e1`)** | **123 (85.4%)** | **46** | **25,683** |
| All four stages (`e3`) | 124 (86.1%) | 46 | 25,663 |
| All four stages, few-shot prompt (`e5a`) | 131 (91.0%) | 46 | 42,367 |
| All four stages, larger model (`e6`) | 131 (91.0%) | 47 | 26,321 |
| No LLM (`e7`) | 87 (60.4%) | 0 | 0 |

The LLM is `gpt-4o-mini`, except `gpt-4o` in `e6`. Its median response time was about 1.2 s. Regex settled 98 of the 144 messages, each in under 1 ms.

**Held-out test set: 30 everyday messages**

| Pipeline | Correct | LLM calls | Tokens |
| --- | --- | --- | --- |
| LLM only (`e0`) | 25 (83.3%) | 30 | 16,840 |
| **Regex, then LLM (`e1`)** | **30 (100%)** | **11** | **6,236** |

What I take from this:

- **Regex does most of the work.** The cache and vector stages barely changed the result on this data, so `e1` is the simplest pipeline worth using.
- **The LLM is not a safe default for amounts.** It rounded `2,345.75` to `2,346` and invented an amount for a message that had none.
- **Most remaining errors are in the item text,** such as leaving "2 แก้ว" in the item name, rather than in the money.

### Limits

- All messages are synthetic and the sets are small, so gaps of a few messages are not conclusive.
- The stress set was used for development. `e1` first scored 120 (83.3%); its errors exposed a bug that read `พันสอง` (1,200) as 1,002, and the table shows the result after the fix.
- 17 stress messages closely resemble training examples. This can favor `e3`, `e5a`, `e6` and `e7`, which use those examples; `e0` and `e1` do not.

## Development

```bash
uv run ruff format --check && uv run ruff check && uv run mypy && uv run pytest
```

CI runs these checks, then replays the configs that have a file in `baselines/` and fails if accuracy drops by more than 1 point.

```
src/baanbanchi/
  parsing/    Thai amounts, number words, keywords
  stages/     regex, cache, vector, llm
  pipeline/   runs stages in order and validates output
  llm/        OpenAI client, prompts, record and replay
  embedding/  embedders and vector index
  eval/       datasets, metrics, reports, regression checks
  cli.py      the bb command
```

Labels follow [docs/labeling.md](docs/labeling.md).
