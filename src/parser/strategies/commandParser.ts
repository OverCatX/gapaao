// Detects fixed keyword commands from the user:
//   สรุป   → summary
//   ล่าสุด → recent
//   ช่วยเหลือ / help / ? → help

import { ok } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { Command } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';
import { COMMANDS } from '@/shared/constants';
import type { ParseStrategy, StrategyParseResult } from './parseStrategy';

export class CommandParser implements ParseStrategy {
  canParse(text: string): boolean {
    const t = text.trim();
    return (
      COMMANDS.SUMMARY.includes(t as never) ||
      COMMANDS.RECENT.includes(t as never) ||
      COMMANDS.HELP.includes(t as never)
    );
  }

  parse(text: string): Result<StrategyParseResult, AppError> | null {
    const t = text.trim();

    if (COMMANDS.SUMMARY.includes(t as never)) {
      return ok(this.result({ type: 'summary' }, 'summary-keyword'));
    }

    if (COMMANDS.RECENT.includes(t as never)) {
      return ok(this.result({ type: 'recent' }, 'recent-keyword'));
    }

    if (COMMANDS.HELP.includes(t as never)) {
      return ok(this.result({ type: 'help' }, 'help-keyword'));
    }

    return null;
  }

  private result(command: Command, matchedPattern: string): StrategyParseResult {
    return { command, confidence: 1.0, matchedPattern };
  }
}
