from baanbanchi.pipeline import StageOutput, StageResult


def decided(result: StageResult) -> StageOutput:
    assert isinstance(result, StageOutput), f"stage abstained: {result}"
    return result
