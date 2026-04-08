
// Converts raw amount strings from user messages into Money value objects.
// Handles: commas, decimals, k/K suffix, Thai digits, 50.- shorthand,
//          no-space บาท suffix, negative amounts (for delete/edit context).

import { ok, err, type Result } from '@/shared/result';
import { ValidationError } from '@/domain/errors/appError';
import { Money } from '@/domain/values/money';

/** Map Thai digit characters (๐–๙) to ASCII (0–9) */
export function thaiToAsciiDigits(raw: string): string {
  return raw.replace(/[๐-๙]/g, (ch) =>
    String(ch.codePointAt(0)! - '๐'.codePointAt(0)!)
  );
}

/**
 * Confidence score for a parsed amount.
 * Used by the ConfidenceRouter to decide whether to invoke the AI fallback.
 */
export interface AmountParseResult {
  value: number;
  /** 0.0 – 1.0 */
  confidence: number;
  /** Human-readable label of which pattern matched */
  matchedPattern: string;
}

/**
 * Parse an amount string from user input into a raw numeric value + confidence.
 *
 * Supported formats:
 *   "50"          → 50        (confidence 1.0)
 *   "45.50"       → 45.5      (confidence 1.0)
 *   "5,000"       → 5000      (confidence 1.0)
 *   "5k" / "5K"   → 5000      (confidence 1.0)
 *   "50.-" / "50-"→ 50        (confidence 1.0)  Thai round-baht shorthand
 *   "50บาท"       → 50        (confidence 1.0)  no-space บาท suffix
 *   "๕๐"          → 50        (confidence 1.0)  Thai digits
 *   "-50" / "−50" → -50       (confidence 1.0)  negative (delete/edit context)
 *
 * Returns null if the string cannot be recognised as any amount pattern.
 */
export function parseAmountRaw(raw: string): AmountParseResult | null {
  // 1. Convert Thai digits → ASCII
  let s = thaiToAsciiDigits(raw.trim());

  // 2. Detect and strip leading negative sign (ASCII hyphen or Unicode minus)
  const isNegative = /^[-−]/.test(s);
  if (isNegative) s = s.slice(1).trimStart();

  // 3. Strip trailing บาท (with or without space)
  s = s.replace(/\s*บาท$/, '');

  // 4. Strip Thai round-baht shorthand: "50.-" or "50-"
  s = s.replace(/\.-$/, '').replace(/-$/, '');

  // 5. Strip commas (1,000 → 1000)
  s = s.replace(/,/g, '');

  // 6. Handle k/K suffix (5k → 5000)
  const kMatch = s.match(/^([\d.]+)[kK]$/);
  if (kMatch) {
    const base = parseFloat(kMatch[1]);
    if (isNaN(base)) return null;
    const value = (isNegative ? -1 : 1) * base * 1000;
    return { value, confidence: 1.0, matchedPattern: 'k-suffix' };
  }

  // 7. Plain numeric
  if (!/^\d+(\.\d+)?$/.test(s)) return null;

  const base = parseFloat(s);
  if (isNaN(base)) return null;

  const value = (isNegative ? -1 : 1) * base;
  return { value, confidence: 1.0, matchedPattern: isNegative ? 'negative-numeric' : 'numeric' };
}

/**
 * Parse an amount string into a validated Money value object.
 * Convenience wrapper around parseAmountRaw + Money.create().
 *
 * Returns err(ValidationError) if the string is not a valid amount
 * or if the value is out of the allowed range.
 */
export function parseAmount(raw: string): Result<Money, ValidationError> {
  const parsed = parseAmountRaw(raw);

  if (!parsed) {
    return err(ValidationError.invalidAmount(NaN));
  }

  return Money.create(parsed.value);
}
