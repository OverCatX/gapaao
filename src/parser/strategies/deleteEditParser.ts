// Handles commands to remove or modify an existing transaction.
//
// Delete patterns:
//   "ลบ ค่าข้าว"         → delete by note
//   "ยกเลิก 50"          → delete by amount
//   "เอาออก ค่าข้าว 50"  → delete by note + amount
//
// Edit patterns:
//   "แก้ ค่าข้าว เป็น 60"   → edit note → new amount
//   "แก้ไข ค่าข้าว เป็น 60"
//   "เปลี่ยน ค่าข้าว เป็น 60"
//
// Confidence: 0.95 for exact keyword match

import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { Command } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';
import { ParseError } from '@/domain/errors/appError';
import { parseAmount } from '@/parser/amountParser';
import { TransactionNote } from '@/domain/values/transactionNote';
import { COMMANDS } from '@/shared/constants';
import type { ParseStrategy, StrategyParseResult } from './parseStrategy';

// Amount token (same as expenseParser)
const AMOUNT_TOKEN = '[\\d,๐-๙][\\d,๐-๙.]*(?:[kK]|\\.-|-)?(?:บาท)?';

const DELETE_PREFIX_RE = new RegExp(
  `^(${COMMANDS.DELETE_PREFIX.join('|')})\\s+(.+)$`,
  'u'
);

const EDIT_PREFIX_RE = new RegExp(
  `^(${COMMANDS.EDIT_PREFIX.join('|')})\\s+(.+?)\\s+เป็น\\s+(${AMOUNT_TOKEN})$`,
  'u'
);

// For delete: body can be "<note>", "<amount>", or "<note> <amount>"
const DELETE_NOTE_AMOUNT_RE = new RegExp(
  `^(.+?)\\s+(${AMOUNT_TOKEN})$`,
  'u'
);

const DELETE_AMOUNT_ONLY_RE = new RegExp(
  `^(${AMOUNT_TOKEN})$`,
  'u'
);

export class DeleteEditParser implements ParseStrategy {
  canParse(text: string): boolean {
    return (
      COMMANDS.DELETE_PREFIX.some((p) => text.startsWith(p)) ||
      COMMANDS.EDIT_PREFIX.some((p) => text.startsWith(p))
    );
  }

  parse(text: string): Result<StrategyParseResult, AppError> | null {
    if (!this.canParse(text)) return null;

    // Try edit first (more specific pattern)
    const editMatch = EDIT_PREFIX_RE.exec(text);
    if (editMatch) {
      return this.buildEdit(editMatch[2], editMatch[3], text);
    }

    // Try delete
    const deleteMatch = DELETE_PREFIX_RE.exec(text);
    if (deleteMatch) {
      return this.buildDelete(deleteMatch[2], text);
    }

    return err(ParseError.invalidFormat(text));
  }

  private buildEdit(
    rawNote: string,
    rawAmount: string,
    originalText: string
  ): Result<StrategyParseResult, AppError> {
    const noteResult = TransactionNote.create(rawNote.trim());
    if (!noteResult.ok) {
      return err(ParseError.noNote(originalText));
    }

    const amountResult = parseAmount(rawAmount);
    if (!amountResult.ok) {
      return err(amountResult.error);
    }

    const command: Command = {
      type: 'edit',
      note: noteResult.value,
      newAmount: amountResult.value,
    };

    return ok({ command, confidence: 1.0, matchedPattern: 'edit-keyword' });
  }

  private buildDelete(
    body: string,
    originalText: string
  ): Result<StrategyParseResult, AppError> {
    // Case 1: amount only (e.g. "ลบ 50")
    const amountOnly = DELETE_AMOUNT_ONLY_RE.exec(body.trim());
    if (amountOnly) {
      const amountResult = parseAmount(amountOnly[1]);
      if (amountResult.ok) {
        const command: Command = { type: 'delete', amount: amountResult.value };
        return ok({ command, confidence: 1.0, matchedPattern: 'delete-amount' });
      }
    }

    // Case 2: note + amount (e.g. "ลบ ค่าข้าว 50")
    const noteAmount = DELETE_NOTE_AMOUNT_RE.exec(body.trim());
    if (noteAmount) {
      const noteResult = TransactionNote.create(noteAmount[1].trim());
      const amountResult = parseAmount(noteAmount[2]);
      if (noteResult.ok && amountResult.ok) {
        const command: Command = {
          type: 'delete',
          note: noteResult.value,
          amount: amountResult.value,
        };
        return ok({ command, confidence: 1.0, matchedPattern: 'delete-note-amount' });
      }
    }

    // Case 3: note only (e.g. "ลบ ค่าข้าว")
    const noteResult = TransactionNote.create(body.trim());
    if (!noteResult.ok) {
      return err(ParseError.noNote(originalText));
    }

    const command: Command = { type: 'delete', note: noteResult.value };
    return ok({ command, confidence: 1.0, matchedPattern: 'delete-note' });
  }
}
