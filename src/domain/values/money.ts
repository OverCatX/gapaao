// Immutable, self-validating. Stores amount as integer satangs
// (×100) internally to eliminate IEEE 754 float precision bugs.
//
// e.g.  0.1 + 0.2 in JS = 0.30000000000000004
//       Money(0.1).add(Money(0.2)).toNumber() = 0.3  ✅

import { ok, err, type Result } from '@/shared/result';
import { ValidationError } from '@/domain/errors/appError';
import { MAX_AMOUNT, MIN_AMOUNT } from '@/shared/constants';

export class Money {
  /** Internal: stored as integer satangs (baht × 100) */
  private readonly satangs: number;

  private constructor(satangs: number) {
    this.satangs = satangs;
  }

  // ── Factory 

  /**
   * Create a Money from a baht value (e.g. 50, 45.50).
   * Returns err(ValidationError) if outside allowed range.
   */
  static create(baht: number): Result<Money, ValidationError> {
    if (!isFinite(baht) || isNaN(baht)) {
      return err(ValidationError.invalidAmount(baht));
    }

    if (baht < MIN_AMOUNT || baht > MAX_AMOUNT) {
      return err(ValidationError.invalidAmount(baht));
    }

    // Round to nearest satang before storing
    const satangs = Math.round(baht * 100);
    return ok(new Money(satangs));
  }

  /**
   * Create Money from satangs directly (e.g. from database storage).
   * Skips range validation — use only for trusted internal data.
   */
  static fromSatangs(satangs: number): Money {
    return new Money(Math.round(satangs));
  }

  /** Return value in baht (e.g. 50.25) */
  toNumber(): number {
    return this.satangs / 100;
  }

  /** Return value in satangs (e.g. 5025) — for DB storage */
  toSatangs(): number {
    return this.satangs;
  }

  /** Add two Money values — returns a new Money (immutable) */
  add(other: Money): Money {
    return new Money(this.satangs + other.satangs);
  }

  /** Subtract — returns new Money. Does NOT validate result range. */
  subtract(other: Money): Money {
    return new Money(this.satangs - other.satangs);
  }

  /** True if this amount is greater than other */
  greaterThan(other: Money): boolean {
    return this.satangs > other.satangs;
  }

  /** Value equality — two Money are equal iff satangs are equal */
  equals(other: Money): boolean {
    return this.satangs === other.satangs;
  }

  /**
   * Format as comma-separated baht string.
   * e.g. Money(15000) → "15,000"
   *      Money(45.5)  → "45.50"
   */
  format(): string {
    const baht = this.toNumber();
    const hasDecimal = this.satangs % 100 !== 0;

    return baht.toLocaleString('th-TH', {
      minimumFractionDigits: hasDecimal ? 2 : 0,
      maximumFractionDigits: 2,
    });
  }

  /** Human-readable with unit, e.g. "50 บาท", "1,500 บาท" */
  toString(): string {
    return `${this.format()} บาท`;
  }

  static zero(): Money {
    return new Money(0);
  }

  isZero(): boolean {
    return this.satangs === 0;
  }
}
