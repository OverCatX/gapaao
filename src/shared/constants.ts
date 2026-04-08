
/** User conversation state timeout (5 minutes) */
export const STATE_TIMEOUT_MS = 5 * 60 * 1000;

/** Default number of recent transactions to show */
export const DEFAULT_RECENT_LIMIT = 5;

/** Maximum allowed transaction amount */
export const MAX_AMOUNT = 10_000_000;

/** Minimum allowed transaction amount */
export const MIN_AMOUNT = 0.01;

/** Maximum allowed characters for a transaction note */
export const MAX_NOTE_LENGTH = 100;

/** Minimum meaningful note length (after trim) */
export const MIN_NOTE_LENGTH = 1;

/** time to show loading */
export const LOADING_TIME = 60;

// ── Thai Command Keywords ──────────────────────────────────

export const COMMANDS = {
  SUMMARY: ['สรุป'],
  RECENT: ['ล่าสุด'],
  HELP: ['ช่วยเหลือ', 'help', '?', 'วิธีใช้'],
  INCOME_PREFIX: ['รับ', 'ได้', 'รายรับ'],

  /**
   * Verbs/suffixes that signal income when they appear in a note *before* the amount.
   * Used by MultiItemParser to detect mixed batches like "แม่ให้ 20000 พ่อให้ 10000".
   */
  INCOME_VERBS: ['ให้', 'โอนมา', 'จ่ายมา', 'คืน', 'ส่งมา'],

  /** Prefixes that signal a delete/cancel intent */
  DELETE_PREFIX: ['ลบ', 'ยกเลิก', 'เอาออก'],

  /** Prefixes that signal an edit/change intent */
  EDIT_PREFIX: ['แก้', 'แก้ไข', 'เปลี่ยน'],

  /**
   * Natural-language expense verb prefixes.
   * These are stripped before re-parsing as a plain expense.
   */
  NATURAL_EXPENSE_PREFIX: ['จ่าย', 'ซื้อ', 'โอน', 'เสีย', 'ใช้จ่าย', 'ใช้'],

  /**
   * Natural-language filler suffixes.
   * These are stripped after the amount to clean up the note.
   */
  NATURAL_SUFFIX: ['ไป', 'มา', 'เมื่อกี้', 'เมื่อวาน', 'วันนี้', 'เมื่อคืน', 'เมื่อเช้า', 'ตอนเช้า', 'ตอนเย็น'],

  /**
   * Date-hint keywords mapped to DateHint values.
   * Matched at the end of a message after the amount.
   */
  DATE_HINT_MAP: {
    เมื่อวาน: 'yesterday',
    วานนี้: 'yesterday',
    เมื่อคืน: 'tonight',
    วันนี้: 'today',
    เมื่อเช้า: 'today',
    ตอนเช้า: 'today',
    ตอนเย็น: 'today',
    เมื่อกี้: 'today',
  } as Record<string, 'today' | 'yesterday' | 'tonight'>,
} as const;

/** LINE webhook copy — separate from MESSAGES to avoid circular refs in builders */
const WEBHOOK_MSG = {
  DELETE_HEADER: 'ฟีเจอร์ลบรายการกำลังพัฒนาอยู่ค่ะ',
  EDIT_HEADER: 'ฟีเจอร์แก้ไขรายการกำลังพัฒนาอยู่ค่ะ',
} as const;

// ── Thai Reply Messages ────────────────────────────────────

export const MESSAGES = {
  WELCOME: [
    'สวัสดีค่ะ! ยินดีต้อนรับสู่ Gapaao',
    '',
    'บันทึกรายจ่าย: พิมพ์ "ค่าข้าว 50"',
    'บันทึกรายรับ: พิมพ์ "รับ เงินเดือน 15000"',
    'ดูสรุป: พิมพ์ "สรุป"',
    'ดูล่าสุด: พิมพ์ "ล่าสุด"',
    '',
    'ลองพิมพ์เลยค่ะ! 😊',
  ].join('\n'),

  HELP: [
    'คำสั่งที่ใช้ได้:',
    '',
    'บันทึกรายจ่าย:',
    '   ค่าข้าว 50',
    '   กาแฟ 45.50 บาท',
    '   ค่าเช่า 5,000',
    '   ค่าเช่า 5k',
    '',
    'บันทึกรายรับ:',
    '   รับ เงินเดือน 15000',
    '   ได้ โบนัส 5000',
    '',
    'สรุป — ดูยอดรวมเดือนนี้',
    'ล่าสุด — ดู 5 รายการล่าสุด',
    'ช่วยเหลือ — แสดงข้อความนี้',
  ].join('\n'),

  NON_TEXT: 'กรุณาพิมพ์ข้อความค่ะ 📝\nลองพิมพ์ "ช่วยเหลือ" เพื่อดูตัวอย่าง',
  NO_TRANSACTIONS: 'ยังไม่มีรายการในเดือนนี้ค่ะ\nลองพิมพ์ "ค่าข้าว 50" เพื่อเริ่มบันทึก!',

  SUCCESS: {
    TRANSACTION: (prefix: string, note: string, amount: string) => `บันทึกราย${prefix}สำเร็จ\n📝 ${note}\nจำนวน ${amount} บาท`,
    SUMMARY: (month: number, year: number, income: string, expense: string, balance: string, count: number) => 
      `สรุปเดือน ${month}/${year}\nรายรับ: ${income} บ.\nรายจ่าย: ${expense} บ.\nคงเหลือ: ${balance} บ.\nรวม: ${count} รายการ`,
    RECENT_HEADER: '5 รายการล่าสุด\n\n'
  },
  
  ERROR: {
    UNKNOWN_COMMAND: 'ไม่เข้าใจคำสั่งค่ะ\n\n',
    SYSTEM_CRASH: 'เกิดข้อผิดพลาดของระบบ กรุณาลองใหม่ภายหลังค่ะ',
    UNEXPECTED: 'เกิดข้อผิดพลาดที่ไม่คาดคิด ทีมงานรับทราบแล้วค่ะ',
    
    // Parse Errors
    NO_AMOUNT: 'กรุณาระบุจำนวนเงินด้วยค่ะ\nตัวอย่าง: ค่าข้าว 50',
    NO_NOTE: 'กรุณาระบุรายการด้วยค่ะ\nตัวอย่าง: ค่าข้าว 50',
    INVALID_FORMAT: 'ไม่เข้าใจค่ะ ลองพิมพ์: ค่าข้าว 50\nหรือพิมพ์ "ช่วยเหลือ" เพื่อดูคำสั่ง',
    
    // Validation Errors
    INVALID_AMOUNT: 'จำนวนเงินต้องมากกว่า 0 และไม่เกิน 10,000,000 บาทค่ะ',
    EMPTY_NOTE: 'กรุณาระบุรายละเอียดด้วยค่ะ\nตัวอย่าง: ค่าข้าว 50',
    NOTE_TOO_LONG: (length: number) => `ายละเอียดยาวเกินไปค่ะ (${length}/100 ตัวอักษร)\nกรุณาย่อให้สั้นลงหน่อยนะคะ`,
    
    // Database Errors
    DB_CONNECTION_FAILED: 'ระบบขัดข้องชั่วคราว กรุณาลองใหม่อีกครั้งค่ะ',
    DB_DUPLICATE_EVENT: 'บันทึกแล้วก่อนหน้านี้ค่ะ',
    DB_QUERY_FAILED: 'ไม่สามารถดึงข้อมูลได้ กรุณาลองใหม่ค่ะ',
  },

  /** LINE webhook orchestrator — user-facing copy */
  WEBHOOK: {
    DELETE_PLACEHOLDER_HEADER: WEBHOOK_MSG.DELETE_HEADER,
    EDIT_PLACEHOLDER_HEADER: WEBHOOK_MSG.EDIT_HEADER,

    buildDeletePlaceholder: (parts: { note?: string; amountFormatted?: string }) => {
      const lines: string[] = [WEBHOOK_MSG.DELETE_HEADER];
      if (parts.note !== undefined) lines.push(`รายการ: ${parts.note}`);
      if (parts.amountFormatted !== undefined) lines.push(`จำนวน: ${parts.amountFormatted} บาท`);
      return lines.join('\n');
    },

    buildEditPlaceholder: (note: string, newAmountFormatted: string) =>
      [WEBHOOK_MSG.EDIT_HEADER, `รายการ: ${note}`, `จำนวนใหม่: ${newAmountFormatted} บาท`].join('\n'),

    BATCH_HEADER: (count: number) => `บันทึก ${count} รายการ:\n`,
    BATCH_PREFIX_INCOME: 'รับ',
    BATCH_PREFIX_EXPENSE: 'จ่าย',
    BATCH_LINE_OK: (note: string, amountFormatted: string, prefix: string) =>
      `✓ ${note} ${amountFormatted} บาท (${prefix})`,
    BATCH_LINE_ERR: (note: string, errorMessage: string) => `✗ ${note} — ${errorMessage}`,
    BATCH_PARTIAL_FAILURE: '\nบางรายการบันทึกไม่สำเร็จค่ะ',
  },
} as const;
