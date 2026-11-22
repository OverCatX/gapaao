from collections.abc import Callable, Sequence
from enum import StrEnum
from functools import cache
from pathlib import Path

import openai

from baanbanchi.config import (
    CacheStageConfig,
    EmbeddingConfig,
    EmbeddingProvider,
    LLMStageConfig,
    PipelineConfig,
    PromptVariant,
    RegexStageConfig,
    StageConfig,
    StageKind,
    VectorStageConfig,
)
from baanbanchi.embedding import Embedder, HashingEmbedder, OpenAIEmbedder, VectorIndex
from baanbanchi.llm import (
    FewShotPrompt,
    LabeledExample,
    LLMClient,
    OpenAIClient,
    PromptBuilder,
    RecordingClient,
    RecordingStore,
    ReplayClient,
    ZeroShotPrompt,
)
from baanbanchi.parsing import KeywordCategoryClassifier, ThaiAmountExtractor
from baanbanchi.pipeline import (
    GatedStage,
    PipelineObserver,
    Stage,
    TieredPipeline,
    TransactionValidator,
)
from baanbanchi.stages import (
    CacheStage,
    CacheWriter,
    InMemoryCacheStore,
    LLMStage,
    RegexStage,
    VectorStage,
)

SdkProvider = Callable[[], openai.OpenAI]
CACHE_TRUSTED_STAGES = frozenset({StageKind.VECTOR, StageKind.LLM})


class LLMMode(StrEnum):
    LIVE = "live"
    RECORD = "record"
    REPLAY = "replay"


def llm_client(
    mode: LLMMode, recordings: Path, sdk: SdkProvider, *, simulate_latency: bool = False
) -> LLMClient:
    match mode:
        case LLMMode.LIVE:
            return OpenAIClient(sdk())
        case LLMMode.RECORD:
            return RecordingClient(OpenAIClient(sdk()), RecordingStore(recordings))
        case LLMMode.REPLAY:
            return ReplayClient(RecordingStore(recordings), simulate_latency=simulate_latency)


class PipelineFactory:
    def __init__(
        self,
        examples: Sequence[LabeledExample],
        llm: Callable[[], LLMClient],
        sdk: SdkProvider,
    ) -> None:
        self._examples = tuple(examples)
        self._llm = cache(llm)
        self._sdk = cache(sdk)
        self._extractor = ThaiAmountExtractor()

    def build(self, config: PipelineConfig) -> TieredPipeline:
        observers: list[PipelineObserver] = []
        stages = [
            GatedStage(self._stage(stage, observers), stage.threshold) for stage in config.stages
        ]
        return TieredPipeline(stages, TransactionValidator(), observers)

    def _stage(self, config: StageConfig, observers: list[PipelineObserver]) -> Stage:
        match config:
            case RegexStageConfig():
                return RegexStage(self._extractor, KeywordCategoryClassifier(), name=config.kind)
            case CacheStageConfig():
                store = InMemoryCacheStore()
                observers.append(CacheWriter(store, CACHE_TRUSTED_STAGES))
                return CacheStage(store, name=config.kind)
            case VectorStageConfig():
                embedder = self._embedder(config.embedding)
                index = VectorIndex.build(embedder, self._examples)
                return VectorStage(
                    embedder, index, self._extractor, config.neighbours, name=config.kind
                )
            case LLMStageConfig():
                return LLMStage(
                    self._llm(),
                    self._prompt(config),
                    config.model,
                    config.output,
                    temperature=config.temperature,
                    max_retries=config.max_retries,
                    name=config.kind,
                )

    def _embedder(self, config: EmbeddingConfig) -> Embedder:
        match config.provider:
            case EmbeddingProvider.HASHING:
                return HashingEmbedder(config.dimensions)
            case EmbeddingProvider.OPENAI:
                return OpenAIEmbedder(self._sdk(), config.model, config.dimensions)

    def _prompt(self, config: LLMStageConfig) -> PromptBuilder:
        match config.prompt:
            case PromptVariant.ZERO_SHOT:
                return ZeroShotPrompt()
            case PromptVariant.FEW_SHOT:
                return FewShotPrompt(self._examples, config.few_shot_examples)
