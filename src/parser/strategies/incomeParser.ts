// Handles income messages like:
//   "รับ เงินเดือน 15000"
//   "ได้ โบนัส 5,000 บาท"
//   "รายรับ ค่าเช่า 2k"
//   "รับ เงินเดือน 15000 #เงินเดือน"
//   "ได้ โบนัส 5000 เมื่อวาน"

import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { Command, DateHint, ParsedTransaction } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';
import { ParseError } from '@/domain/errors/appError';
import { parseAmount } from '@/parser/amountParser';
import { TransactionNote } from '@/domain/values/transactionNote';
import { COMMANDS } from '@/shared/constants';
import type { ParseStrategy, StrategyParseResult } from './parseStrategy';

const PREFIX_PATTERN = COMMANDS.INCOME_PREFIX.join('|');
const DATE_KEYWORDS = Object.keys(COMMANDS.DATE_HINT_MAP).join('|');
const CATEGORY_PATTERN = '(?:\\s+#([\\w\\u0E00-\\u0E7F]+))?';
const DATE_PATTERN = `(?:\\s+(${DATE_KEYWORDS}))?`;

// Pattern: <prefix> <note> <amount> [บาท] [#category] [date]
const INCOME_RE = new RegExp(
  `^(?:${PREFIX_PATTERN})\\s+(.+?)\\s+([\\d,๐-๙][\\d,๐-๙.]*(?:[kK]|\\.-|-)?(?:บาท)?)(?:\\s*บาท)?${CATEGORY_PATTERN}${DATE_PATTERN}$`,
  'u'
);

function extractDateHint(keyword: string | undefined): DateHint | undefined {
  if (!keyword) return undefined;
  return COMMANDS.DATE_HINT_MAP[keyword as keyof typeof COMMANDS.DATE_HINT_MAP];
}

export class IncomeParser implements ParseStrategy {
  canParse(text: string): boolean {
    if (/\n/.test(text)) return false;
    return COMMANDS.INCOME_PREFIX.some((prefix) => text.startsWith(prefix));
  }

  parse(text: string): Result<StrategyParseResult, AppError> | null {
    if (!this.canParse(text)) return null;

    const match = INCOME_RE.exec(text);
    if (!match) {
      return err(ParseError.noAmount(text));
    }

    const [, rawNote, rawAmount, rawCategory, rawDate] = match;

    const noteResult = TransactionNote.create(rawNote.trim());
    if (!noteResult.ok) {
      return err(noteResult.error);
    }

    const amountResult = parseAmount(rawAmount);
    if (!amountResult.ok) {
      return err(amountResult.error);
    }

    const category = rawCategory?.trim() || undefined;
    const dateHint = extractDateHint(rawDate);
    const hasExtra = !!(category || dateHint);

    const data: ParsedTransaction = {
      type: 'income',
      note: noteResult.value,
      amount: amountResult.value,
      ...(category ? { category } : {}),
      ...(dateHint ? { dateHint } : {}),
    };

    const command: Command = { type: 'transaction', data };

    return ok({
      command,
      confidence: hasExtra ? 0.95 : 1.0,
      matchedPattern: 'income-prefix',
    });
  }
}
