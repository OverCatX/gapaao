// Handles messages that contain multiple expense/income items in one shot.
//
// Supported formats:
//   Newline-separated:   "ค่าข้าว 50\nกาแฟ 40"
//   Space-separated:     "ค่าข้าว 50 กาแฟ 40"
//   Mixed with บาท:      "ค่าข้าว 50บาท กาแฟ 40"
//   Mixed income+expense: "กินข้าว 50 แม่ให้ 20000"
//
// Produces: Command { type: 'batch', items: ParsedTransaction[] }
//
// Confidence:
//   1.0 — all items parsed cleanly
//   0.70 — at least one item was ambiguous (partial match)

import { ok } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { Command, ParsedTransaction } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';
import { COMMANDS } from '@/shared/constants';
import type { ParseStrategy, StrategyParseResult } from './parseStrategy';
import { ExpenseParser } from './expenseParser';
import { IncomeParser } from './incomeParser';
import { splitExpenseLineIntoItems } from '@/parser/multiItemSplit';

const AMOUNT_TOKEN_RE = /[\d,๐-๙][\d,๐-๙.]*(?:[kK]|\.-|-)?(?:บาท)?/u;

const expenseParser = new ExpenseParser();
const incomeParser = new IncomeParser();

const INCOME_VERB_SORTED = [...COMMANDS.INCOME_VERBS].sort((a, b) => b.length - a.length);
const INCOME_VERB_RE = new RegExp(`(?:${INCOME_VERB_SORTED.join('|')})$`, 'u');

const INCOME_PREFIX_SORTED = [...COMMANDS.INCOME_PREFIX].sort((a, b) => b.length - a.length);
const INCOME_PREFIX_RE = new RegExp(`^(?:${INCOME_PREFIX_SORTED.join('|')})`, 'u');

function isIncomeSegment(segment: string): boolean {
  if (INCOME_PREFIX_RE.test(segment)) return true;

  const noteMatch = segment.match(/^(.+?)\s+[\d,๐-๙]/u);
  if (noteMatch) {
    const note = noteMatch[1];
    return INCOME_VERB_RE.test(note);
  }
  return false;
}

export class MultiItemParser implements ParseStrategy {
  canParse(text: string): boolean {
    if (!/[\d๐-๙]/.test(text)) return false;
    if (/\n/.test(text)) return true;
    const amountMatches = text.match(new RegExp(AMOUNT_TOKEN_RE.source, 'gu'));
    return (amountMatches?.length ?? 0) >= 2;
  }

  parse(text: string): Result<StrategyParseResult, AppError> | null {
    if (!this.canParse(text)) return null;

    const candidates = splitExpenseLineIntoItems(text);
    if (candidates.length < 2) return null;

    const items: ParsedTransaction[] = [];
    let hasAmbiguous = false;

    for (const candidate of candidates) {
      const parsed = this.parseSegment(candidate);
      if (parsed) {
        items.push(parsed);
      } else {
        hasAmbiguous = true;
      }
    }

    if (items.length < 2) return null;

    if (items.length < candidates.length) {
      hasAmbiguous = true;
    }

    const command: Command = { type: 'batch', items };
    return ok({
      command,
      confidence: hasAmbiguous ? 0.70 : 1.0,
      matchedPattern: 'multi-item',
    });
  }

  /**
   * Parse a single segment, detecting whether it's income or expense.
   * Income prefixes ("รับ …") use IncomeParser directly.
   * Income verbs in note ("แม่ให้ 20000") parse as expense then flip to income.
   * Everything else is treated as expense.
   */
  private parseSegment(segment: string): ParsedTransaction | null {
    if (incomeParser.canParse(segment)) {
      const result = incomeParser.parse(segment);
      if (result?.ok) {
        const cmd = result.value.command;
        if (cmd.type === 'transaction') return cmd.data;
      }
    }

    const incomeVerb = isIncomeSegment(segment);

    if (expenseParser.canParse(segment)) {
      const result = expenseParser.parse(segment);
      if (result?.ok) {
        const cmd = result.value.command;
        if (cmd.type === 'transaction') {
          if (incomeVerb) {
            return { ...cmd.data, type: 'income' };
          }
          return cmd.data;
        }
      }
    }

    return null;
  }
}
