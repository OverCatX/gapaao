// Implements TransactionRepository port.
// Converts between Prisma DB rows ↔ Domain entities (Money, TransactionNote).
// User row is auto-created via connectOrCreate — callers only need userId.

import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { PrismaClient } from '@prisma-client';
import { TransactionType } from '@prisma-client';

import { DatabaseError } from '@/domain/errors/appError';
import { Money } from '@/domain/values/money';
import { TransactionNote } from '@/domain/values/transactionNote';
import type { Transaction, CreateTransactionDTO, MonthlySummary } from '@/domain/entities/transaction';
import type { TransactionRepository } from '@/application/ports/transactionRepository';
import { logger } from '@/shared/logger';

// Prisma error code for unique constraint violation
const PRISMA_UNIQUE_VIOLATION = 'P2002';

export class PrismaTransactionRepository implements TransactionRepository {
  constructor(private readonly db: PrismaClient) {}

  async create(data: CreateTransactionDTO): Promise<Result<Transaction, DatabaseError>> {
    try {
      const row = await this.db.transaction.create({
        data: {
          // Ensure the User row exists — create lazily if first transaction
          user: {
            connectOrCreate: {
              where:  { id: data.userId },
              create: { id: data.userId },
            },
          },
          type: data.type === 'expense'
            ? TransactionType.expense
            : TransactionType.income,
          note:          data.note.value,
          amountSatangs: data.amount.toSatangs(),
          webhookEventId: data.webhookEventId ?? null,
        },
      });

      return ok(this.toDomain(row));
    } catch (e: unknown) {
      return this.handleWriteError(e, data.webhookEventId);
    }
  }

  async findRecent(
    userId: string,
    limit: number
  ): Promise<Result<Transaction[], DatabaseError>> {
    try {
      const rows = await this.db.transaction.findMany({
        where: { userId },
        orderBy: { createdAt: 'desc' },
        take: limit,
      });

      return ok(rows.map((r) => this.toDomain(r)));
    } catch (e: unknown) {
      logger.error('findRecent failed', { userId, error: String(e) });
      return err(DatabaseError.queryFailed('findRecent', e));
    }
  }

  async getMonthlySummary(userId: string): Promise<Result<MonthlySummary, DatabaseError>> {
    const now = new Date();
    const startOfMonth    = new Date(now.getFullYear(), now.getMonth(), 1);
    const startOfNextMonth = new Date(now.getFullYear(), now.getMonth() + 1, 1);

    try {
      const [expenseAgg, incomeAgg, count] = await Promise.all([
        this.db.transaction.aggregate({
          where: { userId, type: TransactionType.expense, createdAt: { gte: startOfMonth, lt: startOfNextMonth } },
          _sum: { amountSatangs: true },
        }),
        this.db.transaction.aggregate({
          where: { userId, type: TransactionType.income, createdAt: { gte: startOfMonth, lt: startOfNextMonth } },
          _sum: { amountSatangs: true },
        }),
        this.db.transaction.count({
          where: { userId, createdAt: { gte: startOfMonth, lt: startOfNextMonth } },
        }),
      ]);

      const totalExpense = Money.fromSatangs(expenseAgg._sum.amountSatangs ?? 0);
      const totalIncome  = Money.fromSatangs(incomeAgg._sum.amountSatangs  ?? 0);
      const balance      = totalIncome.subtract(totalExpense);

      return ok({
        year:  now.getFullYear(),
        month: now.getMonth() + 1,
        totalExpense,
        totalIncome,
        balance,
        count,
      });
    } catch (e: unknown) {
      logger.error('getMonthlySummary failed', { userId, error: String(e) });
      return err(DatabaseError.queryFailed('getMonthlySummary', e));
    }
  }

  /**
   * Map a raw Prisma row → Transaction domain entity.
   * row.type is already a TransactionType enum value from the DB.
   */
  private toDomain(row: {
    id: string;
    userId: string;
    type: TransactionType;
    note: string;
    amountSatangs: number;
    webhookEventId: string | null;
    createdAt: Date;
  }): Transaction {
    const noteResult = TransactionNote.create(row.note);
    const note = noteResult.ok
      ? noteResult.value
      : (() => { throw new Error(`Invalid note in DB: "${row.note}"`); })();

    return {
      id:            row.id,
      userId:        row.userId,
      type:          row.type,                          // already typed as 'expense' | 'income'
      note,
      amount:        Money.fromSatangs(row.amountSatangs),
      webhookEventId: row.webhookEventId ?? undefined,
      createdAt:     row.createdAt,
    };
  }

  private handleWriteError(
    e: unknown,
    webhookEventId?: string
  ): Result<never, DatabaseError> {
    if (
      webhookEventId &&
      typeof e === 'object' &&
      e !== null &&
      'code' in e &&
      (e as { code: string }).code === PRISMA_UNIQUE_VIOLATION
    ) {
      logger.warn('Duplicate webhook event', { webhookEventId });
      return err(DatabaseError.duplicateEvent(webhookEventId));
    }

    logger.error('Transaction create failed', { error: String(e) });
    return err(DatabaseError.connectionFailed(e));
  }
}
