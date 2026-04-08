import { describe, it, expect } from 'vitest';
import { MessageParser } from '@/parser/messageParser';

const parser = new MessageParser();

describe('MessageParser (Strategy Chain)', () => {
  // ── Income ────────────────────────────────────────────────

  describe('income messages', () => {
    it('รับ เงินเดือน 15000 — amount is Money, note is TransactionNote', async () => {
      const r = await parser.parse('รับ เงินเดือน 15000');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('income');
        expect(r.value.data.note.value).toBe('เงินเดือน');
        expect(r.value.data.amount.toNumber()).toBe(15000);
      }
    });

    it('ได้ โบนัส 5,000 บาท', async () => {
      const r = await parser.parse('ได้ โบนัส 5,000 บาท');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('income');
        expect(r.value.data.amount.toNumber()).toBe(5000);
      }
    });
  });

  // ── Expense ───────────────────────────────────────────────

  describe('expense messages', () => {
    it('ค่าข้าว 50', async () => {
      const r = await parser.parse('ค่าข้าว 50');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('expense');
        expect(r.value.data.note.value).toBe('ค่าข้าว');
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });

    it('ค่าข้าว 50 บาท', async () => {
      const r = await parser.parse('ค่าข้าว 50 บาท');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });

    it('กาแฟ 45.50', async () => {
      const r = await parser.parse('กาแฟ 45.50');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(45.5);
      }
    });

    it('ค่าเช่า 5,000', async () => {
      const r = await parser.parse('ค่าเช่า 5,000');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(5000);
      }
    });

    it('ค่าเช่า 5k', async () => {
      const r = await parser.parse('ค่าเช่า 5k');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(5000);
      }
    });

    it('50 ค่าข้าว (reversed)', async () => {
      const r = await parser.parse('50 ค่าข้าว');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.type).toBe('expense');
        expect(r.value.data.note.value).toBe('ค่าข้าว');
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });

    it('ค่าข้าว ๕๐ (Thai digits)', async () => {
      const r = await parser.parse('ค่าข้าว ๕๐');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });

    it('Money.format() works on parsed amount', async () => {
      const r = await parser.parse('ค่าเช่า 15000');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.format()).toBe('15,000');
        expect(r.value.data.amount.toString()).toBe('15,000 บาท');
      }
    });
  });

  // ── New patterns ──────────────────────────────────────────

  describe('enhanced expense patterns', () => {
    it('ค่าข้าว 50 #อาหาร — category tag', async () => {
      const r = await parser.parse('ค่าข้าว 50 #อาหาร');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.category).toBe('อาหาร');
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });

    it('ค่าข้าว 50 เมื่อวาน — date hint', async () => {
      const r = await parser.parse('ค่าข้าว 50 เมื่อวาน');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.dateHint).toBe('yesterday');
      }
    });

    it('ค่าข้าว 50.- — round-baht shorthand', async () => {
      const r = await parser.parse('ค่าข้าว 50.-');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });
  });

  describe('multi-item batch', () => {
    it('ค่าข้าว 50\\nกาแฟ 40 — newline separated', async () => {
      const r = await parser.parse('ค่าข้าว 50\nกาแฟ 40');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'batch') {
        expect(r.value.items).toHaveLength(2);
        expect(r.value.items[0].note.value).toBe('ค่าข้าว');
        expect(r.value.items[1].note.value).toBe('กาแฟ');
      }
    });

    it('น้ำชา 20บาท ตีแบต 200 แดกข้าว 30 — space-separated, บาท suffix, 3 transactions', async () => {
      const r = await parser.parse('น้ำชา 20บาท ตีแบต 200 แดกข้าว 30');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'batch') {
        expect(r.value.items).toHaveLength(3);
        expect(r.value.items[0].note.value).toBe('น้ำชา');
        expect(r.value.items[0].amount.toNumber()).toBe(20);
        expect(r.value.items[1].note.value).toBe('ตีแบต');
        expect(r.value.items[1].amount.toNumber()).toBe(200);
        expect(r.value.items[2].note.value).toBe('แดกข้าว');
        expect(r.value.items[2].amount.toNumber()).toBe(30);
      }
    });

    it('กินขนม 20 ตีแบต 90 ซื้อน้ำ 10 แม่ให้ 20000 พ่อให้ 10000 เลี้ยงเพื่อน 500 — mixed income+expense', async () => {
      const r = await parser.parse('กินขนม 20 ตีแบต 90 ซื้อน้ำ 10 แม่ให้ 20000 พ่อให้ 10000 เลี้ยงเพื่อน 500');
      expect(r.ok).toBe(true);
      if (!r.ok) return;
      expect(r.value.type).toBe('batch');
      if (r.value.type !== 'batch') return;
      expect(r.value.items).toHaveLength(6);

      // Expenses
      expect(r.value.items[0].type).toBe('expense');
      expect(r.value.items[0].note.value).toBe('กินขนม');
      expect(r.value.items[0].amount.toNumber()).toBe(20);

      expect(r.value.items[1].type).toBe('expense');
      expect(r.value.items[1].note.value).toBe('ตีแบต');
      expect(r.value.items[1].amount.toNumber()).toBe(90);

      expect(r.value.items[2].type).toBe('expense');
      expect(r.value.items[2].note.value).toBe('ซื้อน้ำ');
      expect(r.value.items[2].amount.toNumber()).toBe(10);

      // Incomes (ให้ verb in note)
      expect(r.value.items[3].type).toBe('income');
      expect(r.value.items[3].note.value).toBe('แม่ให้');
      expect(r.value.items[3].amount.toNumber()).toBe(20000);

      expect(r.value.items[4].type).toBe('income');
      expect(r.value.items[4].note.value).toBe('พ่อให้');
      expect(r.value.items[4].amount.toNumber()).toBe(10000);

      expect(r.value.items[5].type).toBe('expense');
      expect(r.value.items[5].note.value).toBe('เลี้ยงเพื่อน');
      expect(r.value.items[5].amount.toNumber()).toBe(500);
    });

    it('รับ เงินเดือน 15000\\nค่าข้าว 50 — newline mixed with income prefix', async () => {
      const r = await parser.parse('รับ เงินเดือน 15000\nค่าข้าว 50');
      expect(r.ok).toBe(true);
      if (!r.ok) return;
      expect(r.value.type).toBe('batch');
      if (r.value.type !== 'batch') return;
      expect(r.value.items).toHaveLength(2);
      expect(r.value.items[0].type).toBe('income');
      expect(r.value.items[0].note.value).toBe('เงินเดือน');
      expect(r.value.items[0].amount.toNumber()).toBe(15000);
      expect(r.value.items[1].type).toBe('expense');
      expect(r.value.items[1].note.value).toBe('ค่าข้าว');
      expect(r.value.items[1].amount.toNumber()).toBe(50);
    });

    it('เพื่อนคืน 500 กินข้าว 100 — คืน = income verb', async () => {
      const r = await parser.parse('เพื่อนคืน 500 กินข้าว 100');
      expect(r.ok).toBe(true);
      if (!r.ok) return;
      expect(r.value.type).toBe('batch');
      if (r.value.type !== 'batch') return;
      expect(r.value.items).toHaveLength(2);
      expect(r.value.items[0].type).toBe('income');
      expect(r.value.items[0].note.value).toBe('เพื่อนคืน');
      expect(r.value.items[1].type).toBe('expense');
      expect(r.value.items[1].note.value).toBe('กินข้าว');
    });
  });

  describe('natural language', () => {
    it('จ่ายค่าข้าว 50 — natural prefix', async () => {
      const r = await parser.parse('จ่ายค่าข้าว 50');
      expect(r.ok).toBe(true);
      if (r.ok && r.value.type === 'transaction') {
        expect(r.value.data.amount.toNumber()).toBe(50);
      }
    });
  });

  describe('delete / edit', () => {
    it('ลบ ค่าข้าว — delete by note', async () => {
      const r = await parser.parse('ลบ ค่าข้าว');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('delete');
    });

    it('แก้ ค่าข้าว เป็น 60 — edit', async () => {
      const r = await parser.parse('แก้ ค่าข้าว เป็น 60');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('edit');
    });
  });

  // ── Commands ──────────────────────────────────────────────

  describe('command messages', () => {
    it('สรุป → summary', async () => {
      const r = await parser.parse('สรุป');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('summary');
    });

    it('ล่าสุด → recent', async () => {
      const r = await parser.parse('ล่าสุด');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('recent');
    });

    it('ช่วยเหลือ → help', async () => {
      const r = await parser.parse('ช่วยเหลือ');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('help');
    });

    it('help (English) → help', async () => {
      const r = await parser.parse('help');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('help');
    });

    it('ขอดูสรุปหน่อย — contains สรุป, no amount → summary (not AI)', async () => {
      const r = await parser.parse('ขอดูสรุปหน่อย');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('summary');
    });

    it('ขอดูล่าสุดที — contains ล่าสุด → recent', async () => {
      const r = await parser.parse('ขอดูล่าสุดที');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('recent');
    });

    it('ขอวิธีใช้หน่อย — contains วิธีใช้ → help', async () => {
      const r = await parser.parse('ขอวิธีใช้หน่อย');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('help');
    });

    it('จ่ายค่าสรุปงาน — starts with expense verb, no digit: let expense/NL handle, not summary', async () => {
      const r = await parser.parse('จ่ายค่าสรุปงาน');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).not.toBe('summary');
    });
  });

  // ── Unknown / Fallback ────────────────────────────────────

  describe('unknown messages', () => {
    it('สวัสดี → unknown', async () => {
      const r = await parser.parse('สวัสดี');
      expect(r.ok).toBe(true);
      if (r.ok) {
        expect(r.value.type).toBe('unknown');
        if (r.value.type === 'unknown') {
          expect(r.value.text).toBe('สวัสดี');
        }
      }
    });

    it('empty string → unknown', async () => {
      const r = await parser.parse('');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('unknown');
    });

    it('whitespace only → unknown', async () => {
      const r = await parser.parse('   ');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.type).toBe('unknown');
    });
  });

  // ── Parse Errors ──────────────────────────────────────────

  describe('parse error cases', () => {
    it('รับ เงินเดือน (no amount) → ParseError PARSE_NO_AMOUNT', async () => {
      const r = await parser.parse('รับ เงินเดือน');
      expect(r.ok).toBe(false);
      if (!r.ok) expect(r.error.code).toBe('PARSE_NO_AMOUNT');
    });
  });
});
