// Handles expense messages in multiple orderings and enriched formats.
//
// Pattern A  (note first):  "ค่าข้าว 50", "กาแฟ 45.50 บาท", "ค่าเช่า 5k"
// Pattern B  (amount first): "50 ค่าข้าว"
// Pattern C  (category tag): "ค่าข้าว 50 #อาหาร"
// Pattern D  (date hint):    "ค่าข้าว 50 เมื่อวาน"
// Pattern E  (combined):     "ค่าข้าว 50 #อาหาร เมื่อวาน"
//
// Confidence scores:
//   1.0  — exact structured match (note + amount)
//   0.95 — match with category tag or date hint
//   0.90 — match with both category tag and date hint

import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { Command, DateHint, ParsedTransaction } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';
import { ParseError } from '@/domain/errors/appError';
import { parseAmount } from '@/parser/amountParser';
import { TransactionNote } from '@/domain/values/transactionNote';
import { COMMANDS } from '@/shared/constants';
import type { ParseStrategy, StrategyParseResult } from './parseStrategy';

// Matches: 50 | 50.5 | 5,000 | 5k | ๕๐ | 50.- | 50- | 50บาท
// (บาท suffix stripped in amountParser; we just need to detect the token here)
const AMOUNT_TOKEN = '[\\d,๐-๙][\\d,๐-๙.]*(?:[kK]|\\.-|-)?(?:บาท)?';

const CATEGORY_PATTERN = '(?:\\s+#([\\w\\u0E00-\\u0E7F]+))?';

const DATE_KEYWORDS = Object.keys(COMMANDS.DATE_HINT_MAP).join('|');
const DATE_PATTERN = `(?:\\s+(${DATE_KEYWORDS}))?`;


// Pattern A: <note> <amount> [บาท] [#category] [date]
const NOTE_AMOUNT_RE = new RegExp(
  `^(.+?)\\s+(${AMOUNT_TOKEN})(?:\\s*บาท)?${CATEGORY_PATTERN}${DATE_PATTERN}$`,
  'u'
);

// Pattern B: <amount> <note>
const AMOUNT_NOTE_RE = new RegExp(
  `^(${AMOUNT_TOKEN})\\s+(.+)$`,
  'u'
);


function extractDateHint(keyword: string | undefined): DateHint | undefined {
  if (!keyword) return undefined;
  return COMMANDS.DATE_HINT_MAP[keyword as keyof typeof COMMANDS.DATE_HINT_MAP];
}

function confidenceFor(hasCategory: boolean, hasDate: boolean): number {
  if (hasCategory && hasDate) return 0.90;
  if (hasCategory || hasDate) return 0.95;
  return 1.0;
}


export class ExpenseParser implements ParseStrategy {
  canParse(text: string): boolean {
    // Multi-line messages are handled by MultiItemParser, not here
    if (/\n/.test(text)) return false;
    return /[\d๐-๙]/.test(text);
  }

  parse(text: string): Result<StrategyParseResult, AppError> | null {
    if (!this.canParse(text)) return null;

    // Try Pattern A: note first, amount last (+ optional category/date)
    const matchA = NOTE_AMOUNT_RE.exec(text);
    if (matchA) {
      const [, rawNote, rawAmount, rawCategory, rawDate] = matchA;
      return this.buildResult(rawNote, rawAmount, rawCategory, rawDate, text, 'note-amount');
    }

    // Try Pattern B: amount first, note last
    const matchB = AMOUNT_NOTE_RE.exec(text);
    if (matchB) {
      const [, rawAmount, rawNote] = matchB;
      return this.buildResult(rawNote, rawAmount, undefined, undefined, text, 'amount-note');
    }

    if (text.includes(' ')) {
      return err(ParseError.invalidFormat(text));
    }

    return null;
  }

  private buildResult(
    rawNote: string,
    rawAmount: string,
    rawCategory: string | undefined,
    rawDate: string | undefined,
    originalText: string,
    pattern: string
  ): Result<StrategyParseResult, AppError> {
    const noteResult = TransactionNote.create(rawNote.trim());
    if (!noteResult.ok) {
      return err(ParseError.noNote(originalText));
    }

    const amountResult = parseAmount(rawAmount);
    if (!amountResult.ok) {
      return err(amountResult.error);
    }

    const category = rawCategory?.trim() || undefined;
    const dateHint = extractDateHint(rawDate);
    const confidence = confidenceFor(!!category, !!dateHint);

    const data: ParsedTransaction = {
      type: 'expense',
      note: noteResult.value,
      amount: amountResult.value,
      ...(category ? { category } : {}),
      ...(dateHint ? { dateHint } : {}),
    };

    const command: Command = { type: 'transaction', data };

    return ok({ command, confidence, matchedPattern: pattern });
  }
}
