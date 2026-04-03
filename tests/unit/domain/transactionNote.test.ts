import { describe, it, expect } from 'vitest';
import { TransactionNote } from '@/domain/values/transactionNote';

describe('TransactionNote Value Object', () => {
  // ── Factory ────────────────────────────────────────────────

  describe('TransactionNote.create()', () => {
    it('creates note from valid string', () => {
      const r = TransactionNote.create('ค่าข้าว');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.value).toBe('ค่าข้าว');
    });

    it('auto-trims leading and trailing whitespace', () => {
      const r = TransactionNote.create('  ค่าข้าว  ');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.value).toBe('ค่าข้าว');
    });

    it('normalizes multiple internal spaces to one', () => {
      const r = TransactionNote.create('ค่า   ข้าว');
      expect(r.ok).toBe(true);
      if (r.ok) expect(r.value.value).toBe('ค่า ข้าว');
    });

    it('accepts note at exactly max length (100 chars)', () => {
      const r = TransactionNote.create('ก'.repeat(100));
      expect(r.ok).toBe(true);
    });

    it('accepts single character note', () => {
      const r = TransactionNote.create('ก');
      expect(r.ok).toBe(true);
    });

    it('rejects empty string', () => {
      const r = TransactionNote.create('');
      expect(r.ok).toBe(false);
      if (!r.ok) expect(r.error.code).toBe('VALIDATION_EMPTY_NOTE');
    });

    it('rejects whitespace-only string', () => {
      const r = TransactionNote.create('   ');
      expect(r.ok).toBe(false);
      if (!r.ok) expect(r.error.code).toBe('VALIDATION_EMPTY_NOTE');
    });

    it('rejects note exceeding 100 characters', () => {
      const r = TransactionNote.create('ก'.repeat(101));
      expect(r.ok).toBe(false);
      if (!r.ok) {
        expect(r.error.code).toBe('VALIDATION_NOTE_TOO_LONG');
        expect(r.error.toUserMessage()).toContain('101');
      }
    });
  });

  // ── Accessors ──────────────────────────────────────────────

  describe('value / length', () => {
    it('.value returns the trimmed string', () => {
      const r = TransactionNote.create('  กาแฟ  ');
      if (r.ok) expect(r.value.value).toBe('กาแฟ');
    });

    it('.length returns character count of trimmed string', () => {
      const r = TransactionNote.create('กาแฟ');
      if (r.ok) expect(r.value.length).toBe(4);
    });
  });

  // ── truncate() ────────────────────────────────────────────

  describe('truncate()', () => {
    it('returns full string when shorter than limit', () => {
      const r = TransactionNote.create('ค่าข้าว');
      if (r.ok) expect(r.value.truncate(20)).toBe('ค่าข้าว');
    });

    it('appends ellipsis when exceeding limit', () => {
      const r = TransactionNote.create('ค่าข้าวกลางวันและน้ำดื่ม');
      if (r.ok) {
        const truncated = r.value.truncate(8);
        expect(truncated.endsWith('…')).toBe(true);
        expect([...truncated].length).toBeLessThanOrEqual(8);
      }
    });

    it('uses 20 as default max length', () => {
      const long = 'ก'.repeat(25);
      const r = TransactionNote.create(long);
      if (r.ok) {
        const truncated = r.value.truncate();
        expect([...truncated].length).toBeLessThanOrEqual(20);
      }
    });
  });

  // ── Equality ──────────────────────────────────────────────

  describe('equals()', () => {
    it('returns true for same note text', () => {
      const a = TransactionNote.create('ค่าข้าว');
      const b = TransactionNote.create('ค่าข้าว');
      if (a.ok && b.ok) expect(a.value.equals(b.value)).toBe(true);
    });

    it('returns false for different note text', () => {
      const a = TransactionNote.create('ค่าข้าว');
      const b = TransactionNote.create('กาแฟ');
      if (a.ok && b.ok) expect(a.value.equals(b.value)).toBe(false);
    });

    it('treats trimmed equivalents as equal', () => {
      const a = TransactionNote.create('  ค่าข้าว  ');
      const b = TransactionNote.create('ค่าข้าว');
      if (a.ok && b.ok) expect(a.value.equals(b.value)).toBe(true);
    });
  });

  // ── toString() ────────────────────────────────────────────

  describe('toString()', () => {
    it('returns the note value string', () => {
      const r = TransactionNote.create('ค่าข้าว');
      if (r.ok) expect(r.value.toString()).toBe('ค่าข้าว');
    });
  });
});
