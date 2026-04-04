import { describe, it, expect } from 'vitest';
import { parseAmount, thaiToAsciiDigits } from '@/parser/amountParser';

describe('thaiToAsciiDigits()', () => {
  it('converts Thai digits to ASCII', () => {
    expect(thaiToAsciiDigits('๕๐')).toBe('50');
    expect(thaiToAsciiDigits('๑๒๓')).toBe('123');
    expect(thaiToAsciiDigits('๐')).toBe('0');
  });

  it('leaves ASCII digits unchanged', () => {
    expect(thaiToAsciiDigits('50')).toBe('50');
  });

  it('handles mixed Thai and ASCII', () => {
    expect(thaiToAsciiDigits('5๐๐')).toBe('500');
  });
});

describe('parseAmount() → Result<Money>', () => {
  describe('valid inputs', () => {
    it('parses plain integers', () => {
      const r = parseAmount('50');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(50);
    });

    it('parses decimals', () => {
      const r = parseAmount('45.50');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(45.5);
    });

    it('strips commas', () => {
      const r = parseAmount('5,000');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(5000);
    });

    it('handles multiple commas', () => {
      const r = parseAmount('1,000,000');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(1000000);
    });

    it('handles k suffix (lowercase)', () => {
      const r = parseAmount('5k');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(5000);
    });

    it('handles K suffix (uppercase)', () => {
      const r = parseAmount('5K');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(5000);
    });

    it('handles decimal with k suffix', () => {
      const r = parseAmount('1.5k');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(1500);
    });

    it('converts Thai digits', () => {
      const r = parseAmount('๕๐');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(50);
    });

    it('handles Thai digits with comma', () => {
      const r = parseAmount('๕,๐๐๐');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(5000);
    });

    it('trims whitespace', () => {
      const r = parseAmount('  100  ');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(100);
    });

    it('rounds to 2 decimal places (via Money satang storage)', () => {
      const r = parseAmount('45.555');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.toNumber()).toBe(45.56);
    });

    it('returns a Money instance', () => {
      const r = parseAmount('50');
      expect(r.ok).toBe(true);
      if (r.ok) {
        expect(typeof r.value.toNumber).toBe('function');
        expect(typeof r.value.format).toBe('function');
      }
    });
  });

  describe('invalid inputs', () => {
    it('rejects non-numeric string', () => {
      const r = parseAmount('abc');
      expect(r.ok).toBe(false);
    });

    it('rejects zero', () => {
      const r = parseAmount('0');
      expect(r.ok).toBe(false);
    });

    it('rejects negative numbers', () => {
      const r = parseAmount('-50');
      expect(r.ok).toBe(false);
    });

    it('rejects amount exceeding MAX', () => {
      const r = parseAmount('99999999');
      expect(r.ok).toBe(false);
    });

    it('rejects empty string', () => {
      const r = parseAmount('');
      expect(r.ok).toBe(false);
    });

    it('returns ValidationError on failure', () => {
      const r = parseAmount('-1');
      expect(r.ok).toBe(false);
      if (!r.ok) {
        expect(r.error.code).toBe('VALIDATION_INVALID_AMOUNT');
      }
    });
  });
});
