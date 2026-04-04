import { describe, it, expect } from 'vitest';
import { IncomeParser } from '@/parser/strategies/incomeParser';

const parser = new IncomeParser();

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
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('income');
        expect(r.value.data.note.value).toBe('เงินเดือน');
        // Amount is now Money — compare via toNumber()
        expect(r.value.data.amount.toNumber()).toBe(15000);
      }
    });

    it('parses income with บาท suffix', () => {
      const r = parser.parse('รับ โบนัส 5,000 บาท');
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(5000);
        expect(r.value.data.note.value).toBe('โบนัส');
      }
    });

    it('parses income with k suffix', () => {
      const r = parser.parse('รับ ค่าเช่า 2k');
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(2000);
      }
    });

    it('parses income with ได้ prefix', () => {
      const r = parser.parse('ได้ โบนัส 3000');
      expect(r?.ok).toBe(true);
      if (r?.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('income');
        expect(r.value.data.note.value).toBe('โบนัส');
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
