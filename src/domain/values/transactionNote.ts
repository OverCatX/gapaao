// Wraps the free-text note attached to every transaction.
// Rules enforced at construction:
//   - Must not be empty (or whitespace-only)
//   - Max 100 characters (after trim)
//   - Auto-trims leading/trailing whitespace
//   - Normalizes consecutive internal spaces to single space

import { ok, err, type Result } from '@/shared/result';
import { ValidationError } from '@/domain/errors/appError';
import { MAX_NOTE_LENGTH, MIN_NOTE_LENGTH } from '@/shared/constants';

export class TransactionNote {
  private readonly _value: string;

  private constructor(value: string) {
    this._value = value;
  }

  // ── Factory

  /**
   * Create a TransactionNote from raw user input.
   * - Trims whitespace
   * - Normalizes multiple spaces to one
   * Returns err(ValidationError) if invalid.
   */
  static create(raw: string): Result<TransactionNote, ValidationError> {
    const trimmed = raw.trim().replace(/\s+/g, ' ');

    if (trimmed.length < MIN_NOTE_LENGTH) {
      return err(ValidationError.emptyNote());
    }

    if (trimmed.length > MAX_NOTE_LENGTH) {
      return err(ValidationError.noteTooLong(trimmed.length));
    }

    return ok(new TransactionNote(trimmed));
  }

  // ── Accessors 

  /** The validated, trimmed note string */
  get value(): string {
    return this._value;
  }

  /** Character count */
  get length(): number {
    return this._value.length;
  }

  // ── Helpers 

  /** Truncate to `maxLen` chars with ellipsis, for display in short contexts */
  truncate(maxLen: number = 20): string {
    if (this._value.length <= maxLen) return this._value;
    return this._value.slice(0, maxLen - 1) + '…';
  }

  // ── Value Equality ─────────────────────────────────────────

  equals(other: TransactionNote): boolean {
    return this._value === other._value;
  }

  toString(): string {
    return this._value;
  }
}
