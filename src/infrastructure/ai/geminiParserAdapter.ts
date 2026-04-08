// Implements AiParserPort using Google Gemini (gemini-2.0-flash).
//
// Token optimization:
//   - systemInstruction is fixed → Gemini caches it across calls
//   - User prompt = raw text + compact hint (~15-30 tokens)
//   - responseJsonSchema enforces output shape → no JSON validation needed
//   - temperature: 0 + seed: 0 → deterministic
//   - maxOutputTokens: 150 → response is tiny JSON
//
// Estimated cost per call: ~120 input tokens / ~30 output tokens

import { GoogleGenAI } from '@google/genai';
import { z } from 'zod';
import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { AppError } from '@/domain/errors/appError';
import { ParseError } from '@/domain/errors/appError';
import { parseAmount } from '@/parser/amountParser';
import { TransactionNote } from '@/domain/values/transactionNote';
import type { AiParserPort, ParseHint } from '@/parser/ports/aiParserPort';
import type { StrategyParseResult } from '@/parser/strategies/parseStrategy';
import type { Command, ParsedTransaction } from '@/domain/values/parseResult';
import { logger } from '@/shared/logger';

// ── Zod schema (single source of truth for type + runtime validation) ─────────

const AiItemSchema = z.object({
  type: z.enum(['expense', 'income']),
  note: z.string(),
  amount: z.number(),
});

const AiResponseSchema = z.object({
  type: z.enum(['expense', 'income', 'batch', 'delete', 'edit', 'unknown']),
  note: z.string().default(''),
  amount: z.number().default(0),
  newAmount: z.number().optional(),
  items: z.array(AiItemSchema).optional(),
  confidence: z.number().min(0).max(1),
});

type AiResponse = z.infer<typeof AiResponseSchema>;

/** JSON Schema for Gemini responseJsonSchema */
// Derived from AiResponseSchema above — kept in sync manually (Zod → JSON Schema
// conversion libs add unnecessary weight; schema is small enough to inline).

const RESPONSE_JSON_SCHEMA = {
  type: 'object',
  properties: {
    type: {
      type: 'string',
      enum: ['expense', 'income', 'batch', 'delete', 'edit', 'unknown'],
      description: 'ประเภทของคำสั่ง',
    },
    note: { type: 'string', description: 'ชื่อรายการ (ไม่มีจำนวนเงิน)' },
    amount: { type: 'number', description: 'จำนวนเงินในหน่วยบาท' },
    newAmount: { type: 'number', description: 'จำนวนเงินใหม่ (edit เท่านั้น)' },
    items: {
      type: 'array',
      description: 'รายการย่อย (batch เท่านั้น)',
      items: {
        type: 'object',
        properties: {
          type: { type: 'string', enum: ['expense', 'income'] },
          note: { type: 'string' },
          amount: { type: 'number' },
        },
        required: ['type', 'note', 'amount'],
      },
    },
    confidence: { type: 'number', description: 'ความมั่นใจ 0.0–1.0' },
  },
  required: ['type', 'note', 'amount', 'confidence'],
} as const;

/** System instruction (cached by Gemini — not re-tokenized per call) */

const SYSTEM_INSTRUCTION = `คุณคือ parser สำหรับข้อความไทยเกี่ยวกับรายรับ-รายจ่าย
แยกข้อมูลออกมาเป็น JSON ตาม schema ที่กำหนด

ประเภท:
- expense = รายจ่าย (ค่าข้าว, กาแฟ, ค่าเช่า ฯลฯ)
- income  = รายรับ (เงินเดือน, โบนัส, ค่าเช่าที่รับ ฯลฯ)
- batch   = หลายรายการในข้อความเดียว
- delete  = ต้องการลบรายการ
- edit    = ต้องการแก้ไขรายการ
- unknown = ไม่ใช่รายการเงิน

กฎ:
- note คือชื่อรายการ ไม่ใส่จำนวนเงิน
- amount คือตัวเลขเท่านั้น (หน่วยบาท)
- ถ้าไม่แน่ใจ ให้ confidence ต่ำ (0.5–0.7)
- ถ้า unknown ให้ amount=0 note=""`;

export class GeminiParserAdapter implements AiParserPort {
  private readonly client: GoogleGenAI;
  private readonly model: string;

  constructor(apiKey: string, model = 'gemini-2.0-flash') {
    this.client = new GoogleGenAI({ apiKey });
    this.model = model;
  }

  async parse(
    text: string,
    hint?: ParseHint
  ): Promise<Result<StrategyParseResult, AppError>> {
    const userPrompt = buildPrompt(text, hint);

    logger.debug('GeminiParserAdapter: calling API', {
      model: this.model,
      promptLength: userPrompt.length,
      hint,
    });

    let raw: AiResponse;

    try {
      const response = await this.client.models.generateContent({
        model: this.model,
        contents: userPrompt,
        config: {
          systemInstruction: SYSTEM_INSTRUCTION,
          responseMimeType: 'application/json',
          responseJsonSchema: RESPONSE_JSON_SCHEMA,
          temperature: 0,
          seed: 0,
          maxOutputTokens: 150,
        },
      });

      const responseText = response.text;
      if (!responseText) {
        return err(ParseError.invalidFormat('AI returned empty response'));
      }

      // Zod validates and coerces the response — rejects malformed output
      const parsed = AiResponseSchema.safeParse(JSON.parse(responseText));
      if (!parsed.success) {
        logger.warn('GeminiParserAdapter: schema mismatch', {
          issues: parsed.error.issues,
          raw: responseText,
        });
        return err(ParseError.invalidFormat('AI response did not match schema'));
      }

      raw = parsed.data;
    } catch (e) {
      logger.warn('GeminiParserAdapter: API error', { error: String(e) });
      return err(ParseError.invalidFormat(`AI call failed: ${String(e)}`));
    }

    logger.debug('GeminiParserAdapter: response', { raw });

    return buildResult(raw, text);
  }
}

/**
 * Build a compact user prompt.
 * Hint appended only when it carries signal — keeps user turn ≤ 30 tokens.
 */
function buildPrompt(text: string, hint?: ParseHint): string {
  if (!hint || (!hint.possibleType && !hint.extractedNumbers?.length)) {
    return text;
  }

  const parts: string[] = [text];
  if (hint.possibleType) parts.push(`[hint:${hint.possibleType}]`);
  if (hint.extractedNumbers?.length) parts.push(`[nums:${hint.extractedNumbers.join(',')}]`);

  return parts.join(' ');
}

/**
 * Convert the validated AI response into a StrategyParseResult.
 * Note and amount pass through the same domain VOs used by regex strategies.
 */
function buildResult(
  raw: AiResponse,
  originalText: string
): Result<StrategyParseResult, AppError> {
  const confidence = raw.confidence;

  if (raw.type === 'unknown') {
    const command: Command = { type: 'unknown', text: originalText };
    return ok({ command, confidence, matchedPattern: 'ai-unknown' });
  }

  if (raw.type === 'batch' && raw.items?.length) {
    const items: ParsedTransaction[] = [];
    for (const item of raw.items) {
      const noteResult = TransactionNote.create(item.note);
      const amountResult = parseAmount(String(item.amount));
      if (noteResult.ok && amountResult.ok) {
        items.push({ type: item.type, note: noteResult.value, amount: amountResult.value });
      }
    }
    if (items.length === 0) return err(ParseError.invalidFormat(originalText));
    return ok({ command: { type: 'batch', items }, confidence, matchedPattern: 'ai-batch' });
  }

  if (raw.type === 'delete') {
    const noteResult = raw.note ? TransactionNote.create(raw.note) : null;
    const amountResult = raw.amount > 0 ? parseAmount(String(raw.amount)) : null;
    const command: Command = {
      type: 'delete',
      ...(noteResult?.ok ? { note: noteResult.value } : {}),
      ...(amountResult?.ok ? { amount: amountResult.value } : {}),
    };
    return ok({ command, confidence, matchedPattern: 'ai-delete' });
  }

  if (raw.type === 'edit') {
    const noteResult = TransactionNote.create(raw.note);
    const newAmountResult = parseAmount(String(raw.newAmount ?? raw.amount));
    if (!noteResult.ok) return err(ParseError.noNote(originalText));
    if (!newAmountResult.ok) return err(newAmountResult.error);
    return ok({
      command: { type: 'edit', note: noteResult.value, newAmount: newAmountResult.value },
      confidence,
      matchedPattern: 'ai-edit',
    });
  }

  if (raw.type === 'expense' || raw.type === 'income') {
    const noteResult = TransactionNote.create(raw.note);
    const amountResult = parseAmount(String(raw.amount));
    if (!noteResult.ok) return err(ParseError.noNote(originalText));
    if (!amountResult.ok) return err(amountResult.error);
    return ok({
      command: { type: 'transaction', data: { type: raw.type, note: noteResult.value, amount: amountResult.value } },
      confidence,
      matchedPattern: `ai-${raw.type}`,
    });
  }

  return err(ParseError.invalidFormat(originalText));
}
