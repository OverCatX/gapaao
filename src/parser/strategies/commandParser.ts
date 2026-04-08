// Detects fixed keyword commands from the user:
//   สรุป   → summary
//   ล่าสุด → recent
//   ช่วยเหลือ / help / ? → help
//
// Natural phrasing ("ขอดูสรุปหน่อย") uses loose regex: keyword appears in text,
// no digits anywhere, and the line does not start with a transaction verb prefix.
// Patterns are built once at module load from COMMANDS.

import { ok } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { Command } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';
import { COMMANDS } from '@/shared/constants';
import type { ParseStrategy, StrategyParseResult } from './parseStrategy';

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/** Longest first so alternation prefers e.g. "แก้ไข" over "แก้", "ใช้จ่าย" over "ใช้" */
function alternationLongestFirst(keywords: readonly string[]): string {
  const uniq = [...new Set(keywords)];
  uniq.sort((a, b) => b.length - a.length);
  return uniq.map(escapeRegExp).join('|');
}

/** `(?!(?:prefix1|prefix2)…)` — line must not *start* with any blocking prefix */
function buildNegativeLeadingPrefixLookahead(): string {
  const alt = alternationLongestFirst([
    ...COMMANDS.NATURAL_EXPENSE_PREFIX,
    ...COMMANDS.INCOME_PREFIX,
    ...COMMANDS.DELETE_PREFIX,
    ...COMMANDS.EDIT_PREFIX,
  ]);
  return `(?!(?:${alt}))`;
}

/** `^(?!(?:...blocking...))(?!.*[\d๐-๙])` — not a prefix-led txn line, no Thai/ASCII digits */
const LOOSE_PREAMBLE = `^${buildNegativeLeadingPrefixLookahead()}(?!.*[\\d๐-๙])`;

const EXACT_SUMMARY_RE = new RegExp(`^(?:${alternationLongestFirst(COMMANDS.SUMMARY)})$`, 'u');

const EXACT_RECENT_RE = new RegExp(`^(?:${alternationLongestFirst(COMMANDS.RECENT)})$`, 'u');

/** help / ? are ASCII; Thai keywords — case-insensitive for `help` */
const EXACT_HELP_RE = (() => {
  const parts = COMMANDS.HELP.map((k) => (k === '?' ? '\\?' : escapeRegExp(k)));
  return new RegExp(`^(?:${parts.join('|')})$`, 'iu');
})();

/** Loose help: Thai phrases from COMMANDS.HELP only (exclude `help` / `?` — too ambiguous as substring) */
const HELP_LOOSE_BODY = alternationLongestFirst(
  (COMMANDS.HELP as readonly string[]).filter((k) => k !== 'help' && k !== '?')
);

const LOOSE_SUMMARY_RE = new RegExp(
  `${LOOSE_PREAMBLE}.*(?:${alternationLongestFirst(COMMANDS.SUMMARY)})`,
  'u'
);

const LOOSE_RECENT_RE = new RegExp(
  `${LOOSE_PREAMBLE}.*(?:${alternationLongestFirst(COMMANDS.RECENT)})`,
  'u'
);

const LOOSE_HELP_RE = new RegExp(`${LOOSE_PREAMBLE}.*(?:${HELP_LOOSE_BODY})`, 'u');

export class CommandParser implements ParseStrategy {
  canParse(text: string): boolean {
    const t = text.trim();
    return (
      EXACT_SUMMARY_RE.test(t) ||
      EXACT_RECENT_RE.test(t) ||
      EXACT_HELP_RE.test(t) ||
      LOOSE_SUMMARY_RE.test(t) ||
      LOOSE_RECENT_RE.test(t) ||
      LOOSE_HELP_RE.test(t)
    );
  }

  parse(text: string): Result<StrategyParseResult, AppError> | null {
    const t = text.trim();

    if (EXACT_SUMMARY_RE.test(t)) {
      return ok(this.result({ type: 'summary' }, 'summary-keyword'));
    }

    if (EXACT_RECENT_RE.test(t)) {
      return ok(this.result({ type: 'recent' }, 'recent-keyword'));
    }

    if (EXACT_HELP_RE.test(t)) {
      return ok(this.result({ type: 'help' }, 'help-keyword'));
    }

    if (LOOSE_SUMMARY_RE.test(t)) {
      return ok(this.result({ type: 'summary' }, 'summary-keyword-loose'));
    }

    if (LOOSE_RECENT_RE.test(t)) {
      return ok(this.result({ type: 'recent' }, 'recent-keyword-loose'));
    }

    if (LOOSE_HELP_RE.test(t)) {
      return ok(this.result({ type: 'help' }, 'help-keyword-loose'));
    }

    return null;
  }

  private result(command: Command, matchedPattern: string): StrategyParseResult {
    return { command, confidence: 1.0, matchedPattern };
  }
}
