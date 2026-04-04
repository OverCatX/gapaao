import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { TransactionRepository } from '../ports/transactionRepository';
import type { Transaction } from '@/domain/entities/transaction';
import type { DatabaseError } from '@/domain/errors/appError';
import { DEFAULT_RECENT_LIMIT } from '@/shared/constants';
import { logger } from '@/shared/logger';

interface GetRecentTransactionsInput {
  userId: string;
  limit?: number;
}

export class GetRecentTransactionsUseCase {
  constructor(private readonly transactionRepo: TransactionRepository) {}

  async execute(input: GetRecentTransactionsInput): Promise<Result<Transaction[], DatabaseError>> {
    const limit = input.limit ?? DEFAULT_RECENT_LIMIT;
    logger.info('Executing GetRecentTransactionsUseCase', { userId: input.userId, limit });

    const result = await this.transactionRepo.findRecent(input.userId, limit);

    if (!result.ok) {
      logger.error('Failed to get recent transactions', { error: result.error.toLogObject() });
      return err(result.error);
    }

    return ok(result.value);
  }
}
