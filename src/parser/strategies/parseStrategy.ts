
// Each parser strategy handles one specific message pattern.
// The MessageParser chains them together, collecting confidence scores,
// and routes to the AI fallback when the best score is below threshold.

import type { Result } from '@/shared/result';
import type { Command } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';

/**
 * Enriched parse result that carries a confidence score so the
 * ConfidenceRouter can decide whether to trust the result or escalate to AI.
 */
export interface StrategyParseResult {
  command: Command;
  /** 0.0 – 1.0. Higher = more certain the regex interpretation is correct. */
  confidence: number;
  /** Short label identifying which regex pattern matched (for logging). */
  matchedPattern: string;
}

export interface ParseStrategy {
  /**
   * Quick pre-check: returns false immediately if this strategy
   * definitely cannot handle the text (avoids expensive regex).
   */
  canParse(text: string): boolean;

  /**
   * Attempt to parse the text into a StrategyParseResult.
   * Returns null if the text doesn't match (try next strategy).
   * Returns Result<StrategyParseResult> if matched (ok or err).
   */
  parse(text: string): Result<StrategyParseResult, AppError> | null;
}
