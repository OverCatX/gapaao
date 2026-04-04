// Switching DB implementations never touches Application layer.

import type { Result } from '@/shared/result';
import type { Transaction, CreateTransactionDTO, MonthlySummary } from '@/domain/entities/transaction';
import type { DatabaseError } from '@/domain/errors/appError';

export interface TransactionRepository {
  /**
   * Persist a new transaction.
   * Returns err(DatabaseError.duplicateEvent) if webhookEventId already exists.
   */
  create(data: CreateTransactionDTO): Promise<Result<Transaction, DatabaseError>>;

  /**
   * Return the N most recent transactions for a user, newest first.
   */
  findRecent(userId: string, limit: number): Promise<Result<Transaction[], DatabaseError>>;

  /**
   * Aggregate totals for the current calendar month.
   */
  getMonthlySummary(userId: string): Promise<Result<MonthlySummary, DatabaseError>>;
}
