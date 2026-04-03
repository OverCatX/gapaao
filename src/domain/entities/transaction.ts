import type { Money } from '@/domain/values/money';
import type { TransactionNote } from '@/domain/values/transactionNote';

export type TransactionType = 'expense' | 'income';

export interface Transaction {
  id: string;
  userId: string;
  type: TransactionType;
  note: TransactionNote;
  amount: Money;
  webhookEventId?: string;
  createdAt: Date;
}

export interface CreateTransactionDTO {
  userId: string;
  type: TransactionType;
  note: TransactionNote;
  amount: Money;
  webhookEventId?: string;
}

export interface MonthlySummary {
  year: number;
  month: number;
  totalExpense: Money;
  totalIncome: Money;
  balance: Money;   // income - expense
  count: number;
}
