import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { TransactionRepository } from '../ports/transactionRepository';
import type { MonthlySummary } from '@/domain/entities/transaction';
import type { DatabaseError } from '@/domain/errors/appError';
import { logger } from '@/shared/logger';

interface GetSummaryInput {
  userId: string;
}

export class GetSummaryUseCase {
  constructor(private readonly transactionRepo: TransactionRepository) {}

  async execute(input: GetSummaryInput): Promise<Result<MonthlySummary, DatabaseError>> {
    logger.info('Executing GetSummaryUseCase', { userId: input.userId });

    const result = await this.transactionRepo.getMonthlySummary(input.userId);

    if (!result.ok) {
      logger.error('Failed to get monthly summary', { error: result.error.toLogObject() });
      return err(result.error);
    }

    return ok(result.value);
  }
}
