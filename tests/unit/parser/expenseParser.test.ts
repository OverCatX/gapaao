import { describe, it, expect } from 'vitest';
import { ExpenseParser } from '@/parser/strategies/expenseParser';

const parser = new ExpenseParser();

describe('ExpenseParser', () => {
  describe('canParse()', () => {
    it('returns true when text contains digits', () => {
      expect(parser.canParse('ค่าข้าว 50')).toBe(true);
      expect(parser.canParse('50 ค่าข้าว')).toBe(true);
    });
    it('returns true for Thai digit text', () => {
      expect(parser.canParse('ค่าข้าว ๕๐')).toBe(true);
    });
    it('returns false when no digits at all', () => {
      expect(parser.canParse('สวัสดี')).toBe(false);
    });
  });

  describe('parse() — Pattern A: note first', () => {
    it('parses "ค่าข้าว 50" — note is TransactionNote', () => {
      const r = parser.parse('ค่าข้าว 50');
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('expense');
        expect(r.value.data.note.value).toBe('ค่าข้าว');
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });

    it('parses with บาท suffix', () => {
      const r = parser.parse('ค่าข้าว 50 บาท');
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(50);
        expect(r.value.data.note.value).toBe('ค่าข้าว');
      }
    });

    it('parses decimal amount', () => {
      const r = parser.parse('กาแฟ 45.50');
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(45.5);
      }
    });

    it('parses comma amount', () => {
      const r = parser.parse('ค่าเช่า 5,000');
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(5000);
      }
    });

    it('parses k suffix', () => {
      const r = parser.parse('ค่าเช่า 5k');
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(5000);
      }
    });

    it('parses Thai digits', () => {
      const r = parser.parse('ค่าข้าว ๕๐');
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });
  });

  describe('parse() — Pattern B: amount first', () => {
    it('parses "50 ค่าข้าว"', () => {
      const r = parser.parse('50 ค่าข้าว');
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('expense');
        expect(r.value.data.note.value).toBe('ค่าข้าว');
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });

    it('parses "5,000 ค่าเช่า"', () => {
      const r = parser.parse('5,000 ค่าเช่า');
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(5000);
      }
    });
  });

  describe('parse() — error and unknown cases', () => {
    it('returns null for pure text (no digit)', () => {
      expect(parser.parse('สวัสดี')).toBeNull();
    });

    it('returns null for single number without note', () => {
      expect(parser.parse('50')).toBeNull();
    });

    it('returns ParseError or null for negative amount format', () => {
      const r = parser.parse('ค่าข้าว -50');
      expect(r === null || (r !== null && !r.ok)).toBe(true);
    });
  });
});
