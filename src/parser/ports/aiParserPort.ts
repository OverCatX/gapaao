// Defines the contract for an AI-powered fallback parser.
// Called by the ConfidenceRouter when no regex strategy reaches
// the confidence threshold (0.85).
//
// Design goals:
//   - Minimize tokens: pass only raw text + a compact hint
//   - No conversation history in the prompt
//   - Implementation injected at runtime (not imported directly)

import type { Result } from '@/shared/result';
import type { AppError } from '@/domain/errors/appError';
import type { StrategyParseResult } from '@/parser/strategies/parseStrategy';

/**
 * Compact pre-analysis hint extracted by the regex layer.
 * Passed to the AI to reduce prompt size and steer the model.
 *
 * Token budget target: ~80 tokens per call including the hint.
 */
export interface ParseHint {
  /**
   * Best guess at the intent based on partial regex matches.
   * Helps the AI skip classification and jump straight to extraction.
   */
  possibleType?: 'expense' | 'income' | 'delete' | 'edit' | 'batch';

  /**
   * All numeric values already extracted from the text.
   * Saves the AI from having to re-parse numbers.
   */
  extractedNumbers?: number[];

  /**
   * Non-numeric Thai words already identified (potential note fragments).
   */
  extractedWords?: string[];

  /**
   * Confidence of the best regex result, so the AI knows how uncertain we are.
   * Range 0.0 – 1.0.
   */
  bestRegexConfidence?: number;
}

/**
 * Port interface for the AI fallback parser.
 * Implementations (e.g. OpenAI, Claude, local LLM) are registered
 * in the DI container and injected into MessageParser.
 */
export interface AiParserPort {
  /**
   * Parse an ambiguous text that regex strategies could not handle confidently.
   *
   * @param text  The original raw user message (trimmed).
   * @param hint  Pre-extracted context to reduce prompt tokens.
   * @returns     A StrategyParseResult (with confidence set by the AI response),
   *              or an AppError if the AI also cannot parse the text.
   */
  parse(text: string, hint?: ParseHint): Promise<Result<StrategyParseResult, AppError>>;
}
