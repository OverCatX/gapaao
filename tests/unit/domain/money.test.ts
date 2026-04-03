import { describe, it, expect } from 'vitest';
import { Money } from '@/domain/values/money';

describe('Money Value Object', () => {
  // ── Factory ────────────────────────────────────────────────

  describe('Money.create()', () => {
    it('creates Money from valid integer baht', () => {
      const r = Money.create(50);
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(50);
    });

    it('creates Money from valid decimal baht', () => {
      const r = Money.create(45.5);
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(45.5);
    });

    it('creates Money from large valid amount', () => {
      const r = Money.create(9_999_999);
      expect(r.ok).toBe(true);
    });

    it('rejects zero', () => {
      const r = Money.create(0);
      expect(r.ok).toBe(false);
      if (!r.ok) expect(r.error.code).toBe('VALIDATION_INVALID_AMOUNT');
    });

    it('rejects negative amounts', () => {
      const r = Money.create(-50);
      expect(r.ok).toBe(false);
    });

    it('rejects amount exceeding MAX_AMOUNT', () => {
      const r = Money.create(99_999_999);
      expect(r.ok).toBe(false);
    });

    it('rejects NaN', () => {
      const r = Money.create(NaN);
      expect(r.ok).toBe(false);
    });

    it('rejects Infinity', () => {
      const r = Money.create(Infinity);
      expect(r.ok).toBe(false);
    });
  });

  // ── Precision (the whole point of this VO) ─────────────────

  describe('Float Precision', () => {
    it('avoids 0.1 + 0.2 = 0.30000000000000004 bug', () => {
      const a = Money.create(0.1);
      const b = Money.create(0.2);
      // Would fail with raw float arithmetic
      expect(a.ok && b.ok).toBe(true);
      if (a.ok && b.ok) {
        const sum = a.value.add(b.value);
        // Should be exactly 0.3, not 0.30000000000000004
        expect(sum.toNumber()).toBe(0.3);
      }
    });

    it('handles 45.50 accurately', () => {
      const r = Money.create(45.5);
      expect(r.ok).toBe(true);
      if (r.ok) {
        expect(r.value.toNumber()).toBe(45.5);
        expect(r.value.toSatangs()).toBe(4550);
      }
    });

    it('rounds to nearest satang on creation', () => {
      // 0.555 baht = 55.5 satangs → rounds to 56 satangs = 0.56 baht
      const r = Money.create(0.555);
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(0.56);
    });
  });

  // ── Arithmetic ─────────────────────────────────────────────

  describe('add()', () => {
    it('adds two Money values correctly', () => {
      const a = Money.create(100);
      const b = Money.create(50);
      expect(a.ok && b.ok).toBe(true);
      if (a.ok && b.ok) {
        expect(a.value.add(b.value).toNumber()).toBe(150);
      }
    });

    it('is commutative (a+b = b+a)', () => {
      const a = Money.create(33.33);
      const b = Money.create(66.66);
      if (a.ok && b.ok) {
        expect(a.value.add(b.value).toNumber())
          .toBe(b.value.add(a.value).toNumber());
      }
    });
  });

  describe('subtract()', () => {
    it('subtracts two Money values', () => {
      const a = Money.create(100);
      const b = Money.create(30);
      if (a.ok && b.ok) {
        expect(a.value.subtract(b.value).toNumber()).toBe(70);
      }
    });
  });

  describe('greaterThan()', () => {
    it('returns true when first > second', () => {
      const a = Money.create(100);
      const b = Money.create(50);
      if (a.ok && b.ok) expect(a.value.greaterThan(b.value)).toBe(true);
    });

    it('returns false when first < second', () => {
      const a = Money.create(50);
      const b = Money.create(100);
      if (a.ok && b.ok) expect(a.value.greaterThan(b.value)).toBe(false);
    });
  });

  // ── Value Equality ─────────────────────────────────────────

  describe('equals()', () => {
    it('returns true for same amount', () => {
      const a = Money.create(50);
      const b = Money.create(50);
      if (a.ok && b.ok) expect(a.value.equals(b.value)).toBe(true);
    });

    it('returns false for different amounts', () => {
      const a = Money.create(50);
      const b = Money.create(100);
      if (a.ok && b.ok) expect(a.value.equals(b.value)).toBe(false);
    });

    it('treats 50.00 and 50 as equal', () => {
      const a = Money.create(50.0);
      const b = Money.create(50);
      if (a.ok && b.ok) expect(a.value.equals(b.value)).toBe(true);
    });
  });

  // ── Display ────────────────────────────────────────────────

  describe('format()', () => {
    it('formats integer without decimal', () => {
      const r = Money.create(1000);
      if (r.ok) expect(r.value.format()).toBe('1,000');
    });

    it('formats small amount without decimal', () => {
      const r = Money.create(50);
      if (r.ok) expect(r.value.format()).toBe('50');
    });

    it('formats decimal to 2 places', () => {
      const r = Money.create(45.5);
      if (r.ok) expect(r.value.format()).toBe('45.50');
    });
  });

  describe('toString()', () => {
    it('appends บาท suffix', () => {
      const r = Money.create(50);
      if (r.ok) expect(r.value.toString()).toBe('50 บาท');
    });

    it('formats large amount with comma and บาท', () => {
      const r = Money.create(15000);
      if (r.ok) expect(r.value.toString()).toBe('15,000 บาท');
    });
  });

  // ── Zero ───────────────────────────────────────────────────

  describe('Money.zero()', () => {
    it('creates a zero Money', () => {
      expect(Money.zero().toNumber()).toBe(0);
      expect(Money.zero().isZero()).toBe(true);
    });

    it('non-zero Money isZero() returns false', () => {
      const r = Money.create(1);
      if (r.ok) expect(r.value.isZero()).toBe(false);
    });
  });

  // ── fromSatangs ────────────────────────────────────────────

  describe('Money.fromSatangs()', () => {
    it('creates Money from satang integer', () => {
      const m = Money.fromSatangs(5000);
      expect(m.toNumber()).toBe(50);
      expect(m.toSatangs()).toBe(5000);
    });
  });
});
