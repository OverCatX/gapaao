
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
  }
} as const;
