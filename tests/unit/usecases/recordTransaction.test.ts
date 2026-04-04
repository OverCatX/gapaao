import { describe, it, expect, vi } from 'vitest';
import { RecordTransactionUseCase } from '@/application/usecases/recordTransaction';
import type { TransactionRepository } from '@/application/ports/transactionRepository';
import { Money } from '@/domain/values/money';
import { TransactionNote } from '@/domain/values/transactionNote';
import { ok, err } from '@/shared/result';
import { DatabaseError } from '@/domain/errors/appError';
import type { ParsedTransaction } from '@/domain/values/parseResult';

describe('RecordTransactionUseCase', () => {
  const mockCreate = vi.fn();
  const mockRepo = {
    create: mockCreate,
  } as unknown as TransactionRepository;

  const useCase = new RecordTransactionUseCase(mockRepo);

  const mockNote = (TransactionNote.create('ข้าวหลาม') as { ok: true, value: TransactionNote }).value;
  const mockAmount = (Money.create(50) as { ok: true, value: Money }).value;

  const mockParsedData: ParsedTransaction = {
    type: 'expense',
    note: mockNote,
    amount: mockAmount,
  };

  it('records transaction successfully', async () => {
    const expectedTx = {
      id: 'tx_123',
      userId: 'user_1',
      type: 'expense',
      note: mockNote,
      amount: mockAmount,
      createdAt: new Date(),
    };

    mockCreate.mockResolvedValueOnce(ok(expectedTx));

    const result = await useCase.execute({
      userId: 'user_1',
      parsedData: mockParsedData,
      webhookEventId: 'event_1',
    });

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.value).toEqual(expectedTx);
    }
    
    expect(mockCreate).toHaveBeenCalledWith({
      userId: 'user_1',
      type: 'expense',
      note: mockNote,
      amount: mockAmount,
      webhookEventId: 'event_1',
    });
  });

  it('returns duplicate event error gracefully', async () => {
    const error = DatabaseError.duplicateEvent('event_1');
    mockCreate.mockResolvedValueOnce(err(error));

    const result = await useCase.execute({
      userId: 'user_1',
      parsedData: mockParsedData,
      webhookEventId: 'event_1',
    });

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.error.code).toBe('DB_DUPLICATE_EVENT');
    }
  });

  it('returns database error when repo fails', async () => {
    const error = DatabaseError.connectionFailed('Connection timeout');
    mockCreate.mockResolvedValueOnce(err(error));

    const result = await useCase.execute({
      userId: 'user_1',
      parsedData: mockParsedData,
    });

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.error.code).toBe('DB_CONNECTION_FAILED');
    }
  });
});
