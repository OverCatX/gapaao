// ============================================================
// Expense Parser Strategy
// ============================================================
// Handles expense messages in two orderings:
//   Pattern A (note first): "ค่าข้าว 50", "กาแฟ 45.50 บาท", "ค่าเช่า 5k"
//   Pattern B (amount first): "50 ค่าข้าว"

import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { Command } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';
import { ParseError } from '@/domain/errors/appError';
import { parseAmount } from '@/parser/amountParser';
import { TransactionNote } from '@/domain/values/transactionNote';
import type { ParseStrategy } from './parseStrategy';

// Amount token pattern — matches all numeric formats including Thai digits
const AMOUNT_TOKEN = '[\\d,๐-๙][\\d,๐-๙.]*[kK]?';

// Pattern A: <note> <amount> [บาท]
const NOTE_AMOUNT_REGEX = new RegExp(
  `^(.+?)\\s+(${AMOUNT_TOKEN})(?:\\s*บาท)?$`,
  'u'
);

// Pattern B: <amount> <note>
const AMOUNT_NOTE_REGEX = new RegExp(
  `^(${AMOUNT_TOKEN})\\s+(.+)$`,
  'u'
);

export class ExpenseParser implements ParseStrategy {
  canParse(text: string): boolean {
    return /[\d๐-๙]/.test(text);
  }

  parse(text: string): Result<Command, AppError> | null {
    if (!this.canParse(text)) return null;

    // Try Pattern A: note first, amount last
    const matchA = NOTE_AMOUNT_REGEX.exec(text);
    if (matchA) {
      const [, rawNote, rawAmount] = matchA;
      return this.buildResult(rawNote, rawAmount, text);
    }

    // Try Pattern B: amount first, note last
    const matchB = AMOUNT_NOTE_REGEX.exec(text);
    if (matchB) {
      const [, rawAmount, rawNote] = matchB;
      return this.buildResult(rawNote, rawAmount, text);
    }

    if (text.includes(' ')) {
      return err(ParseError.invalidFormat(text));
    }

    return null;
  }

  private buildResult(
    rawNote: string,
    rawAmount: string,
    originalText: string
  ): Result<Command, AppError> {
    // Validate note via TransactionNote VO (trims, checks empty/length)
    const noteResult = TransactionNote.create(rawNote);
    if (!noteResult.ok) {
      // emptyNote → treat with PARSE_NO_NOTE semantics for user friendliness
      return err(ParseError.noNote(originalText));
    }

    // parseAmount returns Result<Money>
    const amountResult = parseAmount(rawAmount);
    if (!amountResult.ok) {
      return err(amountResult.error);
    }

    return ok({
      type: 'transaction' as const,
      data: { type: 'expense', note: noteResult.value, amount: amountResult.value },
    });
  }
}
