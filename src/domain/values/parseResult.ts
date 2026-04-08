// Value objects are immutable and equality is based on their content.

import type { TransactionType } from '../entities/transaction';
import type { Money } from './money';
import type { TransactionNote } from './transactionNote';

/** A successfully parsed transaction from a user message */
export interface ParsedTransaction {
  type: TransactionType;
  note: TransactionNote;
  amount: Money;
  /** Optional category extracted from #tag syntax */
  category?: string;
  /** Optional date offset: 'today' | 'yesterday' | 'tonight' */
  dateHint?: DateHint;
}

export type DateHint = 'today' | 'yesterday' | 'tonight';

/**
 * Command — discriminated union of what the user wants to do.
 * Produced by the MessageParser, consumed by the WebhookOrchestrator.
 */
export type Command =
  | { type: 'transaction'; data: ParsedTransaction }
  | { type: 'batch'; items: ParsedTransaction[] }
  | { type: 'delete'; note?: TransactionNote; amount?: Money }
  | { type: 'edit'; note: TransactionNote; newAmount: Money }
  | { type: 'summary' }
  | { type: 'recent' }
  | { type: 'help' }
  | { type: 'unknown'; text: string };
