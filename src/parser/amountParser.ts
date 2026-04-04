// ============================================================
// Amount Parser Utility
// ============================================================
// Converts raw amount strings from user messages into Money value objects.
// Handles: commas, decimals, k/K suffix, Thai digits, validation.

import { err, type Result } from '@/shared/result';
import { ValidationError } from '@/domain/errors/appError';
import { Money } from '@/domain/values/money';

/** Map Thai digit characters (๐–๙) to ASCII (0–9) */
export function thaiToAsciiDigits(raw: string): string {
  return raw.replace(/[๐-๙]/g, (ch) =>
    String(ch.codePointAt(0)! - '๐'.codePointAt(0)!)
  );
}

/**
 * Parse an amount string from user input into a validated Money value object.
 *
 * Supported formats:
 *   "50"        → Money(50)
 *   "45.50"     → Money(45.5)
 *   "5,000"     → Money(5000)
 *   "5k" / "5K" → Money(5000)
 *   "๕๐"        → Money(50)  (Thai digits)
 *
 * Returns err(ValidationError) if amount is out of range.
 */
export function parseAmount(raw: string): Result<Money, ValidationError> {
  // 1. Convert Thai digits → ASCII
  let cleaned = thaiToAsciiDigits(raw.trim());

  // 2. Strip commas (1,000 → 1000)
  cleaned = cleaned.replace(/,/g, '');

  // 3. Handle k/K suffix (5k → 5000)
  const kMatch = cleaned.match(/^([\d.]+)[kK]$/);
  if (kMatch) {
    cleaned = String(parseFloat(kMatch[1]) * 1000);
  }

  // 4. Parse to float
  const baht = parseFloat(cleaned);

  if (isNaN(baht)) {
    return err(ValidationError.invalidAmount(NaN));
  }

  // 5. Delegate range validation + precision to Money.create()
  return Money.create(baht);
}
