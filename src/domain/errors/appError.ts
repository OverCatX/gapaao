// Every error in the system extends AppError.
// - toUserMessage() → Thai text shown to LINE user
// - toLogObject()   → structured object for logging
//
// Use the Result pattern to propagate errors — don't throw AppError
// inside business logic, only catch at the infrastructure boundary.

// ── Base ──────────────────────────────────────────────────

export interface LogObject {
  code: string;
  message: string;
  statusCode: number;
  context?: Record<string, unknown>;
}

export abstract class AppError extends Error {
  abstract readonly code: string;
  abstract readonly statusCode: number;

  constructor(
    message: string,
    readonly context?: Record<string, unknown>
  ) {
    super(message);
    this.name = this.constructor.name;
    // Restore prototype chain (required for extending built-in Error)
    Object.setPrototypeOf(this, new.target.prototype);
  }

  /** User-facing Thai message sent via LINE reply */
  abstract toUserMessage(): string;

  /** Structured object for logger.error() */
  toLogObject(): LogObject {
    return {
      code: this.code,
      message: this.message,
      statusCode: this.statusCode,
      ...(this.context ? { context: this.context } : {}),
    };
  }
}

// ── Parse Errors ──────────────────────────────────────────
// Raised when the message parser cannot extract a valid command.

export class ParseError extends AppError {
  readonly statusCode = 422;

  private constructor(
    readonly code: string,
    message: string,
    private readonly userMsg: string,
    context?: Record<string, unknown>
  ) {
    super(message, context);
  }

  toUserMessage(): string {
    return this.userMsg;
  }

  static noAmount(text: string): ParseError {
    return new ParseError(
      'PARSE_NO_AMOUNT',
      `No amount found in message: "${text}"`,
      '❌ กรุณาระบุจำนวนเงินด้วยค่ะ\nตัวอย่าง: ค่าข้าว 50',
      { text }
    );
  }

  static noNote(text: string): ParseError {
    return new ParseError(
      'PARSE_NO_NOTE',
      `No note found in message: "${text}"`,
      '❌ กรุณาระบุรายการด้วยค่ะ\nตัวอย่าง: ค่าข้าว 50',
      { text }
    );
  }

  static invalidFormat(text: string): ParseError {
    return new ParseError(
      'PARSE_INVALID_FORMAT',
      `Cannot parse message: "${text}"`,
      '❌ ไม่เข้าใจค่ะ ลองพิมพ์: ค่าข้าว 50\nหรือพิมพ์ "ช่วยเหลือ" เพื่อดูคำสั่ง',
      { text }
    );
  }
}

// ── Validation Errors ─────────────────────────────────────
// Raised when parsed data fails business rule validation.

export class ValidationError extends AppError {
  readonly statusCode = 400;

  private constructor(
    readonly code: string,
    message: string,
    private readonly userMsg: string,
    context?: Record<string, unknown>
  ) {
    super(message, context);
  }

  toUserMessage(): string {
    return this.userMsg;
  }

  static invalidAmount(amount: number): ValidationError {
    return new ValidationError(
      'VALIDATION_INVALID_AMOUNT',
      `Invalid amount: ${amount}`,
      '❌ จำนวนเงินต้องมากกว่า 0 และไม่เกิน 10,000,000 บาทค่ะ',
      { amount }
    );
  }

  static emptyNote(): ValidationError {
    return new ValidationError(
      'VALIDATION_EMPTY_NOTE',
      'Transaction note is empty',
      '❌ กรุณาระบุรายละเอียดด้วยค่ะ\nตัวอย่าง: ค่าข้าว 50'
    );
  }

  static noteTooLong(length: number): ValidationError {
    return new ValidationError(
      'VALIDATION_NOTE_TOO_LONG',
      `Transaction note is too long: ${length} characters (max 100)`,
      `❌ รายละเอียดยาวเกินไปค่ะ (${length}/100 ตัวอักษร)\nกรุณาย่อให้สั้นลงหน่อยนะคะ`,
      { length }
    );
  }
}

// ── Database Errors ───────────────────────────────────────
// Raised by repository implementations when DB operations fail.

export class DatabaseError extends AppError {
  readonly statusCode = 500;

  private constructor(
    readonly code: string,
    message: string,
    private readonly userMsg: string,
    context?: Record<string, unknown>
  ) {
    super(message, context);
  }

  toUserMessage(): string {
    return this.userMsg;
  }

  static connectionFailed(cause?: unknown): DatabaseError {
    return new DatabaseError(
      'DB_CONNECTION_FAILED',
      'Database connection failed',
      '⚠️ ระบบขัดข้องชั่วคราว กรุณาลองใหม่อีกครั้งค่ะ',
      { cause: String(cause) }
    );
  }

  /**
   * Duplicate webhook event — idempotency case.
   * This is not really an error for the user; reply as if already saved.
   */
  static duplicateEvent(webhookEventId: string): DatabaseError {
    return new DatabaseError(
      'DB_DUPLICATE_EVENT',
      `Duplicate webhook event: ${webhookEventId}`,
      '✅ บันทึกแล้วก่อนหน้านี้ค่ะ',
      { webhookEventId }
    );
  }

  static queryFailed(operation: string, cause?: unknown): DatabaseError {
    return new DatabaseError(
      'DB_QUERY_FAILED',
      `Database query failed during: ${operation}`,
      '⚠️ ไม่สามารถดึงข้อมูลได้ กรุณาลองใหม่ค่ะ',
      { operation, cause: String(cause) }
    );
  }
}

// ── LINE API Errors ───────────────────────────────────────
// Raised when LINE Messaging API calls fail.
// These are usually silent (we log but don't crash).

export class LineApiError extends AppError {
  readonly statusCode = 502;

  private constructor(
    readonly code: string,
    message: string,
    context?: Record<string, unknown>
  ) {
    super(message, context);
  }

  /**
   * LINE API errors are logged only — no user message needed
   * because we already replied 200 to LINE platform.
   */
  toUserMessage(): string {
    return ''; // Silent error — handled by caller
  }

  static replyFailed(replyToken: string, cause?: unknown): LineApiError {
    return new LineApiError(
      'LINE_REPLY_FAILED',
      'Failed to send LINE reply message',
      { replyToken, cause: String(cause) }
    );
  }

  static tokenExpired(replyToken: string): LineApiError {
    return new LineApiError(
      'LINE_TOKEN_EXPIRED',
      'LINE reply token has expired (>30s)',
      { replyToken }
    );
  }
}

// ── Unexpected / Catch-All Error ──────────────────────────

export class UnexpectedError extends AppError {
  readonly code = 'UNEXPECTED_ERROR';
  readonly statusCode = 500;

  constructor(cause: unknown, context?: Record<string, unknown>) {
    super(
      cause instanceof Error ? cause.message : String(cause),
      context
    );
    if (cause instanceof Error && cause.stack) {
      this.stack = cause.stack;
    }
  }

  toUserMessage(): string {
    return '⚠️ เกิดข้อผิดพลาดที่ไม่คาดคิด ทีมงานรับทราบแล้วค่ะ';
  }

  static wrap(cause: unknown, context?: Record<string, unknown>): UnexpectedError {
    if (cause instanceof UnexpectedError) return cause;
    return new UnexpectedError(cause, context);
  }
}

// ── Type Guard ────────────────────────────────────────────

export function isAppError(error: unknown): error is AppError {
  return error instanceof AppError;
}
