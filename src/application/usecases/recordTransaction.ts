import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { TransactionRepository } from '../ports/transactionRepository';
import type { Transaction } from '@/domain/entities/transaction';
import type { DatabaseError } from '@/domain/errors/appError';
import type { ParsedTransaction } from '@/domain/values/parseResult';
import { logger } from '@/shared/logger';

interface RecordTransactionInput {
  userId: string;
  parsedData: ParsedTransaction;
  webhookEventId?: string;
}

export class RecordTransactionUseCase {
  constructor(private readonly transactionRepo: TransactionRepository) {}

  /**
   * Execute the use case to record a new transaction
   */
  async execute(input: RecordTransactionInput): Promise<Result<Transaction, DatabaseError>> {
    logger.info('Executing RecordTransactionUseCase', { userId: input.userId, type: input.parsedData.type });

    // The amount and note are already validated by their respective Value Objects
    // during the parsing phase. We just need to persist them.

    const result = await this.transactionRepo.create({
      userId: input.userId,
      type: input.parsedData.type,
      note: input.parsedData.note,
      amount: input.parsedData.amount,
      webhookEventId: input.webhookEventId,
    });

    if (!result.ok) {
      if (result.error.code === 'DB_DUPLICATE_EVENT') {
        logger.warn('Duplicate webhook event handled gracefully in UseCase', { webhookEventId: input.webhookEventId });
      } else {
        logger.error('Failed to create transaction in UseCase', { error: result.error.toLogObject() });
      }
      return err(result.error);
    }

    return ok(result.value);
  }
}
