// ============================================================
// Value Objects: ParseResult & Command
// ============================================================
// Value objects are immutable and equality is based on their content.

import type { TransactionType } from '../entities/transaction';

/** A successfully parsed transaction from a user message */
export interface ParsedTransaction {
  type: TransactionType;
  note: string;
  amount: number;
}

/**
 * Command — discriminated union of what the user wants to do.
 * Produced by the MessageParser, consumed by the WebhookOrchestrator.
 */
export type Command =
  | { type: 'transaction'; data: ParsedTransaction }
  | { type: 'summary' }
  | { type: 'recent' }
  | { type: 'help' }
  | { type: 'unknown'; text: string };
