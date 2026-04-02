// ============================================================
// Domain Entity: Transaction
// ============================================================

export type TransactionType = 'expense' | 'income';

export interface Transaction {
  id: string;
  userId: string;
  type: TransactionType;
  note: string;
  amount: number;
  webhookEventId?: string;
  createdAt: Date;
}

export interface CreateTransactionDTO {
  userId: string;
  type: TransactionType;
  note: string;
  amount: number;
  webhookEventId?: string;
}

export interface MonthlySummary {
  year: number;
  month: number;
  totalExpense: number;
  totalIncome: number;
  balance: number;  // income - expense
  count: number;
}
