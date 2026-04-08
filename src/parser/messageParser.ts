// 1. Runs all strategies, collecting the best-confidence result.
// 2. If best confidence >= CONFIDENCE_THRESHOLD → return immediately.
// 3. If best confidence < CONFIDENCE_THRESHOLD AND an AiParserPort
//    is injected → delegate to AI with a compact ParseHint.
// 4. Falls through to { type: 'unknown' } if nothing matches.
//
// Strategy chain order (intentional):
//   1. CommandParser       — exact keyword, fastest
//   2. DeleteEditParser    — delete/edit prefix
//   3. IncomeParser        — income prefix (must precede ExpenseParser)
//   4. MultiItemParser     — multi-item batch detection
//   5. ExpenseParser       — standard expense patterns
//   6. NaturalLanguageParser — filler-stripped sentences

import { ok } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { Command } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';
import { logger } from '@/shared/logger';
import type { ParseStrategy, StrategyParseResult } from './strategies/parseStrategy';
import { CommandParser } from './strategies/commandParser';
import { DeleteEditParser } from './strategies/deleteEditParser';
import { IncomeParser } from './strategies/incomeParser';
import { MultiItemParser } from './strategies/multiItemParser';
import { ExpenseParser } from './strategies/expenseParser';
import { NaturalLanguageParser } from './strategies/naturalLanguageParser';
import type { AiParserPort, ParseHint } from './ports/aiParserPort';
import { thaiToAsciiDigits } from './amountParser';

/** Minimum confidence to trust a regex result without AI fallback */
const CONFIDENCE_THRESHOLD = 0.85;

/**
 * Extract a compact ParseHint from the raw text for the AI fallback.
 * Keeps the prompt small by pre-extracting numbers and Thai words.
 */
function buildHint(
  text: string,
  bestResult: StrategyParseResult | null
): ParseHint {
  const normalised = thaiToAsciiDigits(text);

  const extractedNumbers = [...normalised.matchAll(/[\d.]+/g)]
    .map((m) => parseFloat(m[0]))
    .filter((n) => !isNaN(n));

  // Thai words: sequences of Thai unicode chars (U+0E00–U+0E7F)
  const extractedWords = [...text.matchAll(/[\u0E00-\u0E7F]+/g)].map((m) => m[0]);

  const hint: ParseHint = {
    extractedNumbers,
    extractedWords,
    bestRegexConfidence: bestResult?.confidence,
  };

  if (bestResult) {
    const cmd = bestResult.command;
    if (cmd.type === 'transaction') hint.possibleType = cmd.data.type;
    else if (cmd.type === 'batch') hint.possibleType = 'batch';
    else if (cmd.type === 'delete') hint.possibleType = 'delete';
    else if (cmd.type === 'edit') hint.possibleType = 'edit';
  }

  return hint;
}

export class MessageParser {
  private readonly strategies: ParseStrategy[];

  constructor(
    strategies?: ParseStrategy[],
    private readonly aiParser?: AiParserPort
  ) {
    this.strategies = strategies ?? [
      new CommandParser(),
      new DeleteEditParser(),
      new IncomeParser(),
      new MultiItemParser(),
      new ExpenseParser(),
      new NaturalLanguageParser(),
    ];
  }

  /**
   * Parse a raw user message into a typed Command.
   * Never throws — always returns a Result.
   */
  async parse(text: string): Promise<Result<Command, AppError>> {
    const input = text.trim();

    if (!input) {
      return ok({ type: 'unknown', text: '' });
    }

    let best: { result: StrategyParseResult; strategyName: string } | null = null;

    for (const strategy of this.strategies) {
      if (!strategy.canParse(input)) continue;

      const result = strategy.parse(input);
      if (result === null) continue;

      if (!result.ok) {
        // Strategy matched but returned a parse error — return immediately
        // (e.g. "ลบ" with no body → ParseError.noNote)
        logger.debug('MessageParser strategy error', {
          input,
          strategy: strategy.constructor.name,
          error: result.error.code,
        });
        return result;
      }

      const candidate = result.value;

      logger.debug('MessageParser candidate', {
        input,
        strategy: strategy.constructor.name,
        confidence: candidate.confidence,
        pattern: candidate.matchedPattern,
      });

      if (best === null || candidate.confidence > best.result.confidence) {
        best = { result: candidate, strategyName: strategy.constructor.name };
      }

      // Short-circuit: perfect confidence — no need to check further strategies
      if (candidate.confidence >= 1.0) break;
    }

    if (best && best.result.confidence >= CONFIDENCE_THRESHOLD) {
      logger.debug('MessageParser accepted', {
        input,
        strategy: best.strategyName,
        confidence: best.result.confidence,
        pattern: best.result.matchedPattern,
      });
      return ok(best.result.command);
    }

    if (this.aiParser) {
      const hint = buildHint(input, best?.result ?? null);

      logger.debug('MessageParser delegating to AI', {
        input,
        bestConfidence: best?.result.confidence,
        hint,
      });

      const aiResult = await this.aiParser.parse(input, hint);

      if (aiResult.ok) {
        logger.debug('MessageParser AI accepted', {
          input,
          confidence: aiResult.value.confidence,
          pattern: aiResult.value.matchedPattern,
        });
        return ok(aiResult.value.command);
      }

      // AI also failed — fall through to unknown
      logger.debug('MessageParser AI rejected', { input, error: aiResult.error.code });
    }

    // If we have a low-confidence result and no AI, still use it rather than
    // returning unknown — better to save with low confidence than lose the entry.
    if (best) {
      logger.debug('MessageParser using low-confidence result (no AI available)', {
        input,
        confidence: best.result.confidence,
        pattern: best.result.matchedPattern,
      });
      return ok(best.result.command);
    }

    logger.debug('MessageParser: no strategy matched', { input });
    return ok({ type: 'unknown', text: input });
  }
}

/** Default singleton parser instance (no AI fallback until injected) */
export const messageParser = new MessageParser();
