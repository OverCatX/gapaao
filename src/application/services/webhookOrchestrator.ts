// Controls the main application flow across all boundaries.

import type { UserStateRepository } from '../ports/userStateRepository';
import type { MessageClient } from '../ports/messageClient';
import type { RecordTransactionUseCase } from '../usecases/recordTransaction';
import type { GetSummaryUseCase } from '../usecases/getSummary';
import type { GetRecentTransactionsUseCase } from '../usecases/getRecentTransactions';
import { MessageParser } from '@/parser/messageParser';
import { MESSAGES } from '@/shared/constants';
import { logger } from '@/shared/logger';

export class WebhookOrchestrator {
  constructor(
    private readonly userStateRepo: UserStateRepository,
    private readonly recordTxUseCase: RecordTransactionUseCase,
    private readonly getSummaryUseCase: GetSummaryUseCase,
    private readonly getRecentUseCase: GetRecentTransactionsUseCase,
    private readonly messageClient: MessageClient,
    private readonly messageParser: MessageParser
  ) {}

  /**
   * Main entry point for LINE text messages
   */
  async handleTextMessage(
    userId: string,
    text: string,
    replyToken: string,
    webhookEventId: string
  ): Promise<void> {
    try {
      // 1. Check user state for pending actions (awaiting amount, etc)
      // E.g. const stateResult = await this.userStateRepo.get(userId);

      // 2. Parse message
      const parseResult = this.messageParser.parse(text);

      // 3. Route Command
      if (!parseResult.ok) {
        // Validation Error / parsing error
        await this.messageClient.replyText(replyToken, parseResult.error.toUserMessage());
        return;
      }

      const command = parseResult.value;

      switch (command.type) {
        case 'transaction':
          await this.handleTransaction(userId, replyToken, webhookEventId, command.data);
          break;
        case 'summary':
          await this.handleSummary(userId, replyToken);
          break;
        case 'recent':
          await this.handleRecent(userId, replyToken);
          break;
        case 'help':
        case 'unknown':
          await this.messageClient.replyText(
            replyToken,
            command.type === 'help' ? MESSAGES.HELP : `ไม่เข้าใจคำสั่งค่ะ\n\n${MESSAGES.HELP}`
          );
          break;
      }
    } catch (e: unknown) {
      logger.error('Unhandled error in webhook orchestrator', { error: String(e), webhookEventId });
      await this.messageClient.replyText(replyToken, 'เกิดข้อผิดพลาดของระบบ กรุณาลองใหม่ภายหลังค่ะ');
    }
  }

  /**
   * Handle when a user follows the bot
   */
  async handleFollow(userId: string, replyToken: string): Promise<void> {
    logger.info('User followed bot', { userId });
    await this.messageClient.replyText(replyToken, MESSAGES.WELCOME);
  }

  /**
   * Handle non-text messages (Stickers, Images, etc.)
   */
  async handleNonText(replyToken: string): Promise<void> {
    await this.messageClient.replyText(replyToken, MESSAGES.NON_TEXT);
  }

  private async handleTransaction(
    userId: string,
    replyToken: string,
    webhookEventId: string,
    data: any // using any here for quick setup, should be ParsedTransaction
  ): Promise<void> {
    const result = await this.recordTxUseCase.execute({
      userId,
      parsedData: data,
      webhookEventId,
    });

    if (!result.ok) {
      await this.messageClient.replyText(replyToken, result.error.toUserMessage());
      return;
    }

    const tx = result.value;
    const prefix = tx.type === 'income' ? 'รับ' : 'จ่าย';
    const text = `✅ บันทึกราย${prefix}สำเร็จ\n📝 ${tx.note.value}\n💰 ${tx.amount.format()} บาท`;
    
    await this.messageClient.replyText(replyToken, text);
  }

  private async handleSummary(userId: string, replyToken: string): Promise<void> {
    const result = await this.getSummaryUseCase.execute({ userId });

    if (!result.ok) {
      await this.messageClient.replyText(replyToken, result.error.toUserMessage());
      return;
    }

    const sum = result.value;
    
    if (sum.count === 0) {
      await this.messageClient.replyText(replyToken, MESSAGES.NO_TRANSACTIONS);
      return;
    }

    const text = [
      `📊 สรุปเดือน ${sum.month}/${sum.year}`,
      `รายรับ: ${sum.totalIncome.format()} บ.`,
      `รายจ่าย: ${sum.totalExpense.format()} บ.`,
      `คงเหลือ: ${sum.balance.format()} บ.`,
      `รวม: ${sum.count} รายการ`
    ].join('\n');

    await this.messageClient.replyText(replyToken, text);
  }

  private async handleRecent(userId: string, replyToken: string): Promise<void> {
    const result = await this.getRecentUseCase.execute({ userId });

    if (!result.ok) {
      await this.messageClient.replyText(replyToken, result.error.toUserMessage());
      return;
    }

    const list = result.value;

    if (list.length === 0) {
      await this.messageClient.replyText(replyToken, MESSAGES.NO_TRANSACTIONS);
      return;
    }

    const lines = list.map(tx => {
      const type = tx.type === 'income' ? '🟢' : '🔴';
      return `${type} ${tx.amount.format()} | ${tx.note.truncate(15)}`;
    });

    const text = `📋 5 รายการล่าสุด\n\n${lines.join('\n')}`;
    await this.messageClient.replyText(replyToken, text);
  }
}
