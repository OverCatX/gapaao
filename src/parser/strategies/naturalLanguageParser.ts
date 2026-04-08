// Handles verbose Thai sentences by stripping filler words and
// delegating the cleaned text to ExpenseParser or IncomeParser.
//
// Examples:
//   "จ่ายค่าข้าวไป 50 บาทเมื่อกี้"  → expense: ค่าข้าว 50
//   "ซื้อกาแฟมา 40"                 → expense: กาแฟ 40
//   "ใช้จ่ายค่าเช่า 5000"            → expense: ค่าเช่า 5000
//
// Confidence:
//   0.85 — only prefix stripped
//   0.80 — only suffix stripped
//   0.75 — both prefix and suffix stripped (most filler removed)

import { ok } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { AppError } from '@/domain/errors/appError';
import { COMMANDS } from '@/shared/constants';
import type { ParseStrategy, StrategyParseResult } from './parseStrategy';
import { ExpenseParser } from './expenseParser';
import { IncomeParser } from './incomeParser';

const expenseParser = new ExpenseParser();
const incomeParser = new IncomeParser();

// Build prefix regex: match at start, longest prefix first to avoid partial matches
const SORTED_PREFIXES = [...COMMANDS.NATURAL_EXPENSE_PREFIX].sort((a, b) => b.length - a.length);
const PREFIX_RE = new RegExp(`^(${SORTED_PREFIXES.join('|')})\\s*`, 'u');

// Build suffix regex: match at end
const SORTED_SUFFIXES = [...COMMANDS.NATURAL_SUFFIX].sort((a, b) => b.length - a.length);
const SUFFIX_RE = new RegExp(`\\s*(${SORTED_SUFFIXES.join('|')})$`, 'u');

export class NaturalLanguageParser implements ParseStrategy {
  canParse(text: string): boolean {
    // Must have a digit (amount) AND start with a known natural prefix
    return /[\d๐-๙]/.test(text) && PREFIX_RE.test(text);
  }

  parse(text: string): Result<StrategyParseResult, AppError> | null {
    if (!this.canParse(text)) return null;

    let cleaned = text.trim();
    let strippedPrefix = false;
    let strippedSuffix = false;

    // Strip leading natural-language expense verb
    const prefixMatch = PREFIX_RE.exec(cleaned);
    if (prefixMatch) {
      cleaned = cleaned.slice(prefixMatch[0].length).trim();
      strippedPrefix = true;
    }

    // Strip trailing filler suffix (after the amount)
    const suffixMatch = SUFFIX_RE.exec(cleaned);
    if (suffixMatch) {
      cleaned = cleaned.slice(0, cleaned.length - suffixMatch[0].length).trim();
      strippedSuffix = true;
    }

    if (!cleaned) return null;

    // Determine confidence based on how much was stripped
    let confidence: number;
    if (strippedPrefix && strippedSuffix) {
      confidence = 0.75;
    } else if (strippedPrefix) {
      confidence = 0.85;
    } else {
      confidence = 0.80;
    }

    // Try income first (in case prefix was stripped from an income sentence)
    if (incomeParser.canParse(cleaned)) {
      const result = incomeParser.parse(cleaned);
      if (result?.ok) {
        return ok({
          command: result.value.command,
          confidence,
          matchedPattern: 'natural-income',
        });
      }
    }

    // Try expense
    if (expenseParser.canParse(cleaned)) {
      const result = expenseParser.parse(cleaned);
      if (result?.ok) {
        return ok({
          command: result.value.command,
          confidence,
          matchedPattern: 'natural-expense',
        });
      }
    }

    return null;
  }
}
