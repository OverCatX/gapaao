// ============================================================
// MessageParser — Strategy Chain Orchestrator
// ============================================================
// Runs strategies in order: Income → Expense → Command
// Falls through to { type: 'unknown' } if none match.
//
// Chain order matters:
//   1. IncomeParser  — must go before ExpenseParser (prefix "รับ" could match expense regex)
//   2. ExpenseParser — catches all numeric transactions
//   3. CommandParser — catches fixed keywords

import { ok } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { Command } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';
import { logger } from '@/shared/logger';
import type { ParseStrategy } from './strategies/parseStrategy';
import { IncomeParser } from './strategies/incomeParser';
import { ExpenseParser } from './strategies/expenseParser';
import { CommandParser } from './strategies/commandParser';

export class MessageParser {
  private readonly strategies: ParseStrategy[];

  constructor(strategies?: ParseStrategy[]) {
    // Default chain — order is intentional
    this.strategies = strategies ?? [
      new IncomeParser(),
      new ExpenseParser(),
      new CommandParser(),
    ];
  }

  /**
   * Parse a raw user message into a typed Command.
   * Never throws — always returns a Result.
   */
  parse(text: string): Result<Command, AppError> {
    const input = text.trim();

    if (!input) {
      return ok({ type: 'unknown', text: '' });
    }

    for (const strategy of this.strategies) {
      if (!strategy.canParse(input)) continue;

      const result = strategy.parse(input);
      if (result === null) continue; // Strategy said "not mine" — try next

      logger.debug('MessageParser matched', {
        input,
        strategy: strategy.constructor.name,
        ok: result.ok,
      });

      return result;
    }

    // No strategy matched — unknown command
    logger.debug('MessageParser: no strategy matched', { input });
    return ok({ type: 'unknown', text: input });
  }
}

/** Default singleton parser instance */
export const messageParser = new MessageParser();
