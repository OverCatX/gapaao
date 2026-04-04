// ============================================================
// Income Parser Strategy
// ============================================================
// Handles income messages like:
//   "รับ เงินเดือน 15000"
//   "ได้ โบนัส 5,000 บาท"
//   "รายรับ ค่าเช่า 2k"

import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { Command } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';
import { ParseError } from '@/domain/errors/appError';
import { parseAmount } from '@/parser/amountParser';
import { TransactionNote } from '@/domain/values/transactionNote';
import { COMMANDS } from '@/shared/constants';
import type { ParseStrategy } from './parseStrategy';

// Build prefix regex from constants  (e.g. รับ|ได้|รายรับ)
const PREFIX_PATTERN = COMMANDS.INCOME_PREFIX.join('|');

// Pattern: <prefix> <note> <amount> [บาท]
// e.g. "รับ เงินเดือน 15,000 บาท"
const INCOME_REGEX = new RegExp(
  `^(?:${PREFIX_PATTERN})\\s+(.+?)\\s+([\\d,๐-๙][\\d,๐-๙.]*[kK]?)(?:\\s*บาท)?$`,
  'u'
);

export class IncomeParser implements ParseStrategy {
  canParse(text: string): boolean {
    return COMMANDS.INCOME_PREFIX.some((prefix) => text.startsWith(prefix));
  }

  parse(text: string): Result<Command, AppError> | null {
    if (!this.canParse(text)) return null;

    const match = INCOME_REGEX.exec(text);
    if (!match) {
      return err(ParseError.noAmount(text));
    }

    const [, rawNote, rawAmount] = match;

    // Validate note via TransactionNote VO
    const noteResult = TransactionNote.create(rawNote);
    if (!noteResult.ok) {
      return err(noteResult.error);
    }

    // parseAmount returns Result<Money>
    const amountResult = parseAmount(rawAmount);
    if (!amountResult.ok) {
      return err(amountResult.error);
    }

    return ok({
      type: 'transaction' as const,
      data: { type: 'income', note: noteResult.value, amount: amountResult.value },
    });
  }
}
