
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

// ── Thai Command Keywords ──────────────────────────────────

export const COMMANDS = {
  SUMMARY: ['สรุป'],
  RECENT: ['ล่าสุด'],
  HELP: ['ช่วยเหลือ', 'help', '?', 'วิธีใช้'],
  INCOME_PREFIX: ['รับ', 'ได้', 'รายรับ'],
} as const;

// ── Thai Reply Messages ────────────────────────────────────

export const MESSAGES = {
  WELCOME: [
    'สวัสดีค่ะ! ยินดีต้อนรับสู่ Gapaao',
    '',
    '📝 บันทึกรายจ่าย: พิมพ์ "ค่าข้าว 50"',
    '💰 บันทึกรายรับ: พิมพ์ "รับ เงินเดือน 15000"',
    '📊 ดูสรุป: พิมพ์ "สรุป"',
    '📋 ดูล่าสุด: พิมพ์ "ล่าสุด"',
    '',
    'ลองพิมพ์เลยค่ะ! 😊',
  ].join('\n'),

  HELP: [
    '📖 คำสั่งที่ใช้ได้:',
    '',
    '💸 บันทึกรายจ่าย:',
    '   ค่าข้าว 50',
    '   กาแฟ 45.50 บาท',
    '   ค่าเช่า 5,000',
    '   ค่าเช่า 5k',
    '',
    '💰 บันทึกรายรับ:',
    '   รับ เงินเดือน 15000',
    '   ได้ โบนัส 5000',
    '',
    '📊 สรุป — ดูยอดรวมเดือนนี้',
    '📋 ล่าสุด — ดู 5 รายการล่าสุด',
    '❓ ช่วยเหลือ — แสดงข้อความนี้',
  ].join('\n'),

  NON_TEXT: 'กรุณาพิมพ์ข้อความค่ะ 📝\nลองพิมพ์ "ช่วยเหลือ" เพื่อดูตัวอย่าง',

  NO_TRANSACTIONS: '📋 ยังไม่มีรายการในเดือนนี้ค่ะ\nลองพิมพ์ "ค่าข้าว 50" เพื่อเริ่มบันทึก!',
} as const;
