// Handles messages that contain multiple expense items in one shot.
//
// Supported formats:
//   Newline-separated:   "ค่าข้าว 50\nกาแฟ 40"
//   Space-separated:     "ค่าข้าว 50 กาแฟ 40"
//   Mixed with บาท:      "ค่าข้าว 50บาท กาแฟ 40"
//
// Produces: Command { type: 'batch', items: ParsedTransaction[] }
//
// Confidence:
//   0.90 — all items parsed cleanly
//   0.70 — at least one item was ambiguous (partial match)

import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { Command, ParsedTransaction } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';
import { ParseError } from '@/domain/errors/appError';
import type { ParseStrategy, StrategyParseResult } from './parseStrategy';
import { ExpenseParser } from './expenseParser';

// An item boundary is: one or more non-digit chars followed by an amount token,
// optionally followed by บาท.
// We split on newline first, then try inline splitting.
const AMOUNT_TOKEN_RE = /[\d,๐-๙][\d,๐-๙.]*(?:[kK]|\.-|-)?(?:บาท)?/u;

// Detect inline multi-item: amount followed by at least one Thai/ASCII word char
// e.g. "50 กาแฟ" boundary after amount
const INLINE_SPLIT_RE = /(?<=(?:[\d,๐-๙][\d,๐-๙.]*(?:[kK]|\.-|-)?(?:บาท)?)\s+)(?=[^\d\s๐-๙])/u;

const expenseParser = new ExpenseParser();

/** Split a raw message into candidate item strings */
function splitItems(text: string): string[] {
  // 1. Try newline split first
  const lines = text.split(/\n+/).map((l) => l.trim()).filter(Boolean);
  if (lines.length >= 2) return lines;

  // 2. Try inline split: "ค่าข้าว 50 กาแฟ 40" → ["ค่าข้าว 50", "กาแฟ 40"]
  // Strategy: find positions where an amount token ends and a new word begins
  const parts: string[] = [];
  let remaining = text.trim();

  // Regex to match one item: <non-digit text> <amount> [บาท]
  const ITEM_RE = /^(.+?)\s+([\d,๐-๙][\d,๐-๙.]*(?:[kK]|\.-|-)?(?:\s*บาท)?)/u;

  while (remaining.length > 0) {
    const m = ITEM_RE.exec(remaining);
    if (!m) {
      // Leftover text that doesn't look like an item
      if (parts.length > 0) parts.push(remaining.trim());
      break;
    }
    parts.push(m[0].trim());
    remaining = remaining.slice(m[0].length).trim();
  }

  return parts.length >= 2 ? parts : [];
}

export class MultiItemParser implements ParseStrategy {
  /**
   * Quick check: message must contain a digit AND either a newline
   * or look like it has more than one note+amount pair.
   */
  canParse(text: string): boolean {
    if (!/[\d๐-๙]/.test(text)) return false;
    // Has newline → definitely multi-item candidate
    if (/\n/.test(text)) return true;
    // Inline: must have at least two amount tokens
    const amountMatches = text.match(new RegExp(AMOUNT_TOKEN_RE.source, 'gu'));
    return (amountMatches?.length ?? 0) >= 2;
  }

  parse(text: string): Result<StrategyParseResult, AppError> | null {
    if (!this.canParse(text)) return null;

    const candidates = splitItems(text);
    if (candidates.length < 2) return null;

    const items: ParsedTransaction[] = [];
    let hasAmbiguous = false;

    for (const candidate of candidates) {
      if (!expenseParser.canParse(candidate)) {
        hasAmbiguous = true;
        continue;
      }
      const result = expenseParser.parse(candidate);
      if (!result || !result.ok) {
        hasAmbiguous = true;
        continue;
      }
      const cmd = result.value.command;
      if (cmd.type !== 'transaction') {
        hasAmbiguous = true;
        continue;
      }
      items.push(cmd.data);
    }

    if (items.length < 2) {
      // Not enough clean items — let other strategies handle it
      return null;
    }

    if (items.length < candidates.length) {
      hasAmbiguous = true;
    }

    const command: Command = { type: 'batch', items };
    return ok({
      command,
      confidence: hasAmbiguous ? 0.70 : 0.90,
      matchedPattern: 'multi-item',
    });
  }
}

// Re-export for convenience
export { INLINE_SPLIT_RE };
