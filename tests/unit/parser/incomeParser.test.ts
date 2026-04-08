import { describe, it, expect } from 'vitest';
import { IncomeParser } from '@/parser/strategies/incomeParser';

const parser = new IncomeParser();

/** Helper: unwrap command from StrategyParseResult */
function cmd(r: ReturnType<typeof parser.parse>) {
  if (!r?.ok) return null;
  return r.value.command;
}

describe('IncomeParser', () => {
  describe('canParse()', () => {
    it('returns true for รับ prefix', () => {
      expect(parser.canParse('รับ เงินเดือน 15000')).toBe(true);
    });
    it('returns true for ได้ prefix', () => {
      expect(parser.canParse('ได้ โบนัส 5000')).toBe(true);
    });
    it('returns true for รายรับ prefix', () => {
      expect(parser.canParse('รายรับ ค่าเช่า 2000')).toBe(true);
    });
    it('returns false for expense messages', () => {
      expect(parser.canParse('ค่าข้าว 50')).toBe(false);
    });
  });

  describe('parse()', () => {
    it('parses basic income message — note is TransactionNote', () => {
      const r = parser.parse('รับ เงินเดือน 15000');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.type).toBe('income');
        expect(c.data.note.value).toBe('เงินเดือน');
        expect(c.data.amount.toNumber()).toBe(15000);
      }
    });

    it('parses income with บาท suffix', () => {
      const r = parser.parse('รับ โบนัส 5,000 บาท');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.amount.toNumber()).toBe(5000);
        expect(c.data.note.value).toBe('โบนัส');
      }
    });

    it('parses income with k suffix', () => {
      const r = parser.parse('รับ ค่าเช่า 2k');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.amount.toNumber()).toBe(2000);
      }
    });

    it('parses income with ได้ prefix', () => {
      const r = parser.parse('ได้ โบนัส 3000');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.type).toBe('income');
        expect(c.data.note.value).toBe('โบนัส');
      }
    });

    it('parses income with category tag', () => {
      const r = parser.parse('รับ เงินเดือน 15000 #เงินเดือน');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.category).toBe('เงินเดือน');
      }
    });

    it('parses income with date hint', () => {
      const r = parser.parse('ได้ โบนัส 5000 เมื่อวาน');
      const c = cmd(r);
      expect(r?.ok).toBe(true);
      if (c?.type === 'transaction') {
        expect(c.data.dateHint).toBe('yesterday');
      }
    });

    it('returns null for non-income messages', () => {
      expect(parser.parse('ค่าข้าว 50')).toBeNull();
    });

    it('returns ParseError when no amount after prefix', () => {
      const r = parser.parse('รับ เงินเดือน');
      expect(r?.ok).toBe(false);
      if (r && !r.ok) {
        expect(r.error.code).toBe('PARSE_NO_AMOUNT');
      }
    });
  });
});
