import { describe, it, expect } from 'vitest';
import { ExpenseParser } from '@/parser/strategies/expenseParser';

const parser = new ExpenseParser();

/** Helper: unwrap command from StrategyParseResult */
function cmd(r: ReturnType<typeof parser.parse>) {
  if (!r?.ok) return null;
  return r.value.command;
}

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
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.type).toBe('expense');
        expect(c.data.note.value).toBe('ค่าข้าว');
        expect(c.data.amount.toNumber()).toBe(50);
      }
    });

    it('parses with บาท suffix', () => {
      const r = parser.parse('ค่าข้าว 50 บาท');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.amount.toNumber()).toBe(50);
        expect(c.data.note.value).toBe('ค่าข้าว');
      }
    });

    it('parses decimal amount', () => {
      const r = parser.parse('กาแฟ 45.50');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.amount.toNumber()).toBe(45.5);
      }
    });

    it('parses comma amount', () => {
      const r = parser.parse('ค่าเช่า 5,000');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.amount.toNumber()).toBe(5000);
      }
    });

    it('parses k suffix', () => {
      const r = parser.parse('ค่าเช่า 5k');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.amount.toNumber()).toBe(5000);
      }
    });

    it('parses Thai digits', () => {
      const r = parser.parse('ค่าข้าว ๕๐');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.amount.toNumber()).toBe(50);
      }
    });

    it('parses 50.- round-baht shorthand', () => {
      const r = parser.parse('ค่าข้าว 50.-');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.amount.toNumber()).toBe(50);
      }
    });
  });

  describe('parse() — Pattern A with enrichments', () => {
    it('parses category tag #อาหาร', () => {
      const r = parser.parse('ค่าข้าว 50 #อาหาร');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.category).toBe('อาหาร');
        expect(c.data.amount.toNumber()).toBe(50);
      }
    });

    it('parses date hint เมื่อวาน', () => {
      const r = parser.parse('ค่าข้าว 50 เมื่อวาน');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.dateHint).toBe('yesterday');
      }
    });

    it('parses category + date hint together', () => {
      const r = parser.parse('ค่าข้าว 50 #อาหาร เมื่อวาน');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.category).toBe('อาหาร');
        expect(c.data.dateHint).toBe('yesterday');
      }
    });

    it('confidence is lower when enrichments present', () => {
      const r = parser.parse('ค่าข้าว 50 #อาหาร');
      expect(r?.ok).toBe(true);
      if (r?.ok) expect(r.value.confidence).toBeLessThan(1.0);
    });

    it('confidence is 1.0 for plain note+amount', () => {
      const r = parser.parse('ค่าข้าว 50');
      expect(r?.ok).toBe(true);
      if (r?.ok) expect(r.value.confidence).toBe(1.0);
    });
  });

  describe('parse() — Pattern B: amount first', () => {
    it('parses "50 ค่าข้าว"', () => {
      const r = parser.parse('50 ค่าข้าว');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.type).toBe('expense');
        expect(c.data.note.value).toBe('ค่าข้าว');
        expect(c.data.amount.toNumber()).toBe(50);
      }
    });

    it('parses "5,000 ค่าเช่า"', () => {
      const r = parser.parse('5,000 ค่าเช่า');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.amount.toNumber()).toBe(5000);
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
  });
});
