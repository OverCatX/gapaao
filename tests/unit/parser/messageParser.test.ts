import { describe, it, expect } from 'vitest';
import { MessageParser } from '@/parser/messageParser';

const parser = new MessageParser();

describe('MessageParser (Strategy Chain)', () => {
  // ── Income ────────────────────────────────────────────────

  describe('income messages', () => {
    it('รับ เงินเดือน 15000 — amount is Money, note is TransactionNote', () => {
      const r = parser.parse('รับ เงินเดือน 15000');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('income');
        expect(r.value.data.note.value).toBe('เงินเดือน');
        expect(r.value.data.amount.toNumber()).toBe(15000);
      }
    });

    it('ได้ โบนัส 5,000 บาท', () => {
      const r = parser.parse('ได้ โบนัส 5,000 บาท');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('income');
        expect(r.value.data.amount.toNumber()).toBe(5000);
      }
    });
  });

  // ── Expense ───────────────────────────────────────────────

  describe('expense messages', () => {
    it('ค่าข้าว 50', () => {
      const r = parser.parse('ค่าข้าว 50');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('expense');
        expect(r.value.data.note.value).toBe('ค่าข้าว');
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });

    it('ค่าข้าว 50 บาท', () => {
      const r = parser.parse('ค่าข้าว 50 บาท');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });

    it('กาแฟ 45.50', () => {
      const r = parser.parse('กาแฟ 45.50');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(45.5);
      }
    });

    it('ค่าเช่า 5,000', () => {
      const r = parser.parse('ค่าเช่า 5,000');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(5000);
      }
    });

    it('ค่าเช่า 5k', () => {
      const r = parser.parse('ค่าเช่า 5k');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(5000);
      }
    });

    it('50 ค่าข้าว (reversed)', () => {
      const r = parser.parse('50 ค่าข้าว');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('expense');
        expect(r.value.data.note.value).toBe('ค่าข้าว');
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });

    it('ค่าข้าว ๕๐ (Thai digits)', () => {
      const r = parser.parse('ค่าข้าว ๕๐');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });

    it('Money.format() works on parsed amount', () => {
      const r = parser.parse('ค่าเช่า 15000');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.format()).toBe('15,000');
        expect(r.value.data.amount.toString()).toBe('15,000 บาท');
      }
    });
  });

  // ── Commands ──────────────────────────────────────────────

  describe('command messages', () => {
    it('สรุป → summary', () => {
      const r = parser.parse('สรุป');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('summary');
    });

    it('ล่าสุด → recent', () => {
      const r = parser.parse('ล่าสุด');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('recent');
    });

    it('ช่วยเหลือ → help', () => {
      const r = parser.parse('ช่วยเหลือ');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('help');
    });

    it('help (English) → help', () => {
      const r = parser.parse('help');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('help');
    });
  });

  // ── Unknown / Fallback ────────────────────────────────────

  describe('unknown messages', () => {
    it('สวัสดี → unknown', () => {
      const r = parser.parse('สวัสดี');
      expect(r.ok).toBe(true);
      if (r.ok) {
        expect(r.value.type).toBe('unknown');
        if (r.value.type === 'unknown') {
          expect(r.value.text).toBe('สวัสดี');
        }
      }
    });

    it('empty string → unknown', () => {
      const r = parser.parse('');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('unknown');
    });

    it('whitespace only → unknown', () => {
      const r = parser.parse('   ');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('unknown');
    });
  });

  // ── Parse Errors ──────────────────────────────────────────

  describe('parse error cases', () => {
    it('รับ เงินเดือน (no amount) → ParseError PARSE_NO_AMOUNT', () => {
      const r = parser.parse('รับ เงินเดือน');
      expect(r.ok).toBe(false);
      if (!r.ok) expect(r.error.code).toBe('PARSE_NO_AMOUNT');
    });
  });
});
