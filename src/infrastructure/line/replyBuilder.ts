import { MESSAGES } from '@/shared/constants';
import type { Transaction, MonthlySummary } from '@/domain/entities/transaction';
import type { AppError } from '@/domain/errors/appError';

export class ReplyBuilder {
  static buildTransactionConfirm(tx: Transaction): string {
    const prefix = tx.type === 'income' ? 'รับ' : 'จ่าย';
    return MESSAGES.SUCCESS.TRANSACTION(prefix, tx.note.value, tx.amount.format());
  }

  static buildSummary(summary: MonthlySummary): string {
    if (summary.count === 0) {
      return MESSAGES.NO_TRANSACTIONS;
    }

    return MESSAGES.SUCCESS.SUMMARY(
      summary.month,
      summary.year,
      summary.totalIncome.format(),
      summary.totalExpense.format(),
      summary.balance.format(),
      summary.count
    );
  }

  static buildRecentList(transactions: Transaction[]): string {
    if (transactions.length === 0) {
      return MESSAGES.NO_TRANSACTIONS;
    }

    const lines = transactions.map(tx => {
      const type = tx.type === 'income' ? '🟢' : '🔴';
      return `${type} ${tx.amount.format()} | ${tx.note.truncate(15)}`;
    });

    return `${MESSAGES.SUCCESS.RECENT_HEADER}${lines.join('\n')}`;
  }

  static buildHelp(): string {
    return MESSAGES.HELP;
  }

  static buildWelcome(): string {
    return MESSAGES.WELCOME;
  }

  static buildError(error: AppError): string {
    return error.toUserMessage();
  }
}
