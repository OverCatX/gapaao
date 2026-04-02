import { describe, it, expect } from 'vitest';
import {
  AppError,
  ParseError,
  ValidationError,
  DatabaseError,
  LineApiError,
  UnexpectedError,
  isAppError,
} from '@/domain/errors/appError';

// ── Helper: verify every error satisfies AppError contract ──

function expectAppErrorShape(error: AppError) {
  expect(typeof error.code).toBe('string');
  expect(error.code.length).toBeGreaterThan(0);
  expect(typeof error.statusCode).toBe('number');
  expect(typeof error.message).toBe('string');
  expect(typeof error.toUserMessage()).toBe('string');
  expect(error.toLogObject()).toMatchObject({
    code: error.code,
    message: error.message,
    statusCode: error.statusCode,
  });
  // Must be an actual Error instance (stack traces etc.)
  expect(error).toBeInstanceOf(Error);
}

// ── ParseError ────────────────────────────────────────────

describe('ParseError', () => {
  it('noAmount — has correct code and user message', () => {
    const e = ParseError.noAmount('ค่าข้าว');
    expectAppErrorShape(e);
    expect(e.code).toBe('PARSE_NO_AMOUNT');
    expect(e.statusCode).toBe(422);
    expect(e.toUserMessage()).toContain('จำนวนเงิน');
    expect(e.toLogObject().context).toMatchObject({ text: 'ค่าข้าว' });
  });

  it('noNote — has correct code and user message', () => {
    const e = ParseError.noNote('50');
    expectAppErrorShape(e);
    expect(e.code).toBe('PARSE_NO_NOTE');
    expect(e.toUserMessage()).toContain('รายการ');
    expect(e.toLogObject().context).toMatchObject({ text: '50' });
  });

  it('invalidFormat — suggests help command', () => {
    const e = ParseError.invalidFormat('สวัสดีครับ');
    expectAppErrorShape(e);
    expect(e.code).toBe('PARSE_INVALID_FORMAT');
    expect(e.toUserMessage()).toContain('ช่วยเหลือ');
  });

  it('instanceof checks work correctly', () => {
    const e = ParseError.invalidFormat('test');
    expect(e).toBeInstanceOf(ParseError);
    expect(isAppError(e)).toBe(true);
  });
});

// ── ValidationError ───────────────────────────────────────

describe('ValidationError', () => {
  it('invalidAmount — contains amount info in log context', () => {
    const e = ValidationError.invalidAmount(-10);
    expectAppErrorShape(e);
    expect(e.code).toBe('VALIDATION_INVALID_AMOUNT');
    expect(e.statusCode).toBe(400);
    expect(e.toUserMessage()).toContain('0');
    expect(e.toLogObject().context).toMatchObject({ amount: -10 });
  });

  it('emptyNote — returns user-friendly message', () => {
    const e = ValidationError.emptyNote();
    expectAppErrorShape(e);
    expect(e.code).toBe('VALIDATION_EMPTY_NOTE');
    expect(e.toUserMessage()).toContain('รายละเอียด');
  });
});

// ── DatabaseError ─────────────────────────────────────────

describe('DatabaseError', () => {
  it('connectionFailed — has 500 status and Thai message', () => {
    const e = DatabaseError.connectionFailed(new Error('ECONNREFUSED'));
    expectAppErrorShape(e);
    expect(e.code).toBe('DB_CONNECTION_FAILED');
    expect(e.statusCode).toBe(500);
    expect(e.toUserMessage()).toContain('ระบบขัดข้อง');
  });

  it('duplicateEvent — user message signals already saved (not an error UX)', () => {
    const e = DatabaseError.duplicateEvent('evt_abc123');
    expectAppErrorShape(e);
    expect(e.code).toBe('DB_DUPLICATE_EVENT');
    expect(e.toUserMessage()).toContain('บันทึกแล้ว');
    expect(e.toLogObject().context).toMatchObject({ webhookEventId: 'evt_abc123' });
  });

  it('queryFailed — records operation in log context', () => {
    const e = DatabaseError.queryFailed('findRecent', 'timeout');
    expectAppErrorShape(e);
    expect(e.code).toBe('DB_QUERY_FAILED');
    expect(e.toLogObject().context).toMatchObject({ operation: 'findRecent' });
  });
});

// ── LineApiError ──────────────────────────────────────────

describe('LineApiError', () => {
  it('replyFailed — has empty user message (silent)', () => {
    const e = LineApiError.replyFailed('token_xyz');
    expectAppErrorShape(e);
    expect(e.code).toBe('LINE_REPLY_FAILED');
    expect(e.statusCode).toBe(502);
    expect(e.toUserMessage()).toBe(''); // silent
  });

  it('tokenExpired — has empty user message (silent)', () => {
    const e = LineApiError.tokenExpired('token_expired');
    expect(e.code).toBe('LINE_TOKEN_EXPIRED');
    expect(e.toUserMessage()).toBe('');
  });
});

// ── UnexpectedError ───────────────────────────────────────

describe('UnexpectedError', () => {
  it('wraps an Error correctly', () => {
    const original = new Error('something blew up');
    const e = UnexpectedError.wrap(original);
    expectAppErrorShape(e);
    expect(e.code).toBe('UNEXPECTED_ERROR');
    expect(e.statusCode).toBe(500);
    expect(e.message).toBe('something blew up');
    expect(e.toUserMessage()).toContain('ทีมงาน');
  });

  it('wraps a non-Error value', () => {
    const e = UnexpectedError.wrap('string error');
    expect(e.message).toBe('string error');
  });

  it('does not double-wrap UnexpectedError', () => {
    const e1 = UnexpectedError.wrap(new Error('once'));
    const e2 = UnexpectedError.wrap(e1);
    expect(e2).toBe(e1); // same reference
  });
});

// ── isAppError ────────────────────────────────────────────

describe('isAppError()', () => {
  it('returns true for all AppError subclasses', () => {
    expect(isAppError(ParseError.invalidFormat('x'))).toBe(true);
    expect(isAppError(ValidationError.emptyNote())).toBe(true);
    expect(isAppError(DatabaseError.connectionFailed())).toBe(true);
    expect(isAppError(LineApiError.replyFailed('t'))).toBe(true);
    expect(isAppError(UnexpectedError.wrap(new Error()))).toBe(true);
  });

  it('returns false for plain Error and non-errors', () => {
    expect(isAppError(new Error('plain'))).toBe(false);
    expect(isAppError('string')).toBe(false);
    expect(isAppError(null)).toBe(false);
    expect(isAppError(undefined)).toBe(false);
  });
});
