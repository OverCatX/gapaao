// Controls the main application flow across all boundaries.

import type { UserStateRepository } from '../ports/userStateRepository';
import type { MessageClient } from '../ports/messageClient';
import type { RecordTransactionUseCase } from '../usecases/recordTransaction';
import type { GetSummaryUseCase } from '../usecases/getSummary';
import type { GetRecentTransactionsUseCase } from '../usecases/getRecentTransactions';
import { MessageParser } from '@/parser/messageParser';
import { LOADING_TIME, MESSAGES } from '@/shared/constants';
import { logger } from '@/shared/logger';
import type { ParsedTransaction } from '@/domain/values/parseResult';

import { ReplyBuilder } from '@/infrastructure/line/replyBuilder';
import { UnexpectedError } from '@/domain/errors/appError';

const sleep = (ms: number) => new Promise(resolve => setTimeout(resolve, ms));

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
      // 0. Show loading animation immediately
      await this.messageClient.showLoading(userId, LOADING_TIME).catch(e => {
        logger.warn('Could not show loading animation', { error: String(e), userId });
      });

      // 0.1 Artificial Delay for UX (2.5 seconds)
      await sleep(2500);

      // 1. Check user state for pending actions (awaiting amount, etc)
      // E.g. const stateResult = await this.userStateRepo.get(userId);

      // 2. Parse message (now async — may invoke AI fallback)
      const parseResult = await this.messageParser.parse(text);

      // 3. Route Command
      if (!parseResult.ok) {
        await this.messageClient.replyText(replyToken, ReplyBuilder.buildError(parseResult.error));
        return;
      }

      const command = parseResult.value;

      switch (command.type) {
        case 'transaction':
          await this.handleTransaction(userId, replyToken, webhookEventId, command.data);
          break;

        case 'batch':
          await this.handleBatch(userId, replyToken, webhookEventId, command.items);
          break;

        case 'delete':
          // Placeholder — delete use-case not yet implemented
          await this.messageClient.replyText(
            replyToken,
            MESSAGES.WEBHOOK.buildDeletePlaceholder({
              note: command.note?.value,
              amountFormatted: command.amount?.format(),
            })
          );
          break;

        case 'edit':
          // Placeholder — edit use-case not yet implemented
          await this.messageClient.replyText(
            replyToken,
            MESSAGES.WEBHOOK.buildEditPlaceholder(command.note.value, command.newAmount.format())
          );
          break;

        case 'summary':
          await this.handleSummary(userId, replyToken);
          break;

        case 'recent':
          await this.handleRecent(userId, replyToken);
          break;

        case 'help':
          await this.messageClient.replyText(replyToken, ReplyBuilder.buildHelp());
          break;

        case 'unknown':
          await this.messageClient.replyText(
            replyToken,
            `${MESSAGES.ERROR.UNKNOWN_COMMAND}${ReplyBuilder.buildHelp()}`
          );
          break;
      }
    } catch (e: unknown) {
      const error = UnexpectedError.wrap(e);
      logger.error('Unhandled error in webhook orchestrator', { error: error.toLogObject(), webhookEventId });
      await this.messageClient.replyText(replyToken, error.toUserMessage());
    }
  }

  /**
   * Handle when a user follows the bot
   */
  async handleFollow(userId: string, replyToken: string): Promise<void> {
    logger.info('User followed bot', { userId });
    await this.messageClient.replyText(replyToken, ReplyBuilder.buildWelcome());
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
    data: ParsedTransaction
  ): Promise<void> {
    const result = await this.recordTxUseCase.execute({
      userId,
      parsedData: data,
      webhookEventId,
    });

    if (!result.ok) {
      await this.messageClient.replyText(replyToken, ReplyBuilder.buildError(result.error));
      return;
    }

    const text = ReplyBuilder.buildTransactionConfirm(result.value);
    await this.messageClient.replyText(replyToken, text);
  }

  /**
   * Handle a batch of transactions from a single message.
   * Records each item sequentially and replies with a summary.
   */
  private async handleBatch(
    userId: string,
    replyToken: string,
    webhookEventId: string,
    items: ParsedTransaction[]
  ): Promise<void> {
    const w = MESSAGES.WEBHOOK;
    const lines: string[] = [w.BATCH_HEADER(items.length)];
    let hasError = false;

    for (let i = 0; i < items.length; i++) {
      const item = items[i];
      // Use a derived eventId to keep idempotency per item
      const itemEventId = `${webhookEventId}-${i}`;

      const result = await this.recordTxUseCase.execute({
        userId,
        parsedData: item,
        webhookEventId: itemEventId,
      });

      if (result.ok) {
        const prefix = item.type === 'income' ? w.BATCH_PREFIX_INCOME : w.BATCH_PREFIX_EXPENSE;
        lines.push(w.BATCH_LINE_OK(item.note.value, item.amount.format(), prefix));
      } else {
        lines.push(w.BATCH_LINE_ERR(item.note.value, result.error.toUserMessage()));
        hasError = true;
      }
    }

    if (hasError) {
      lines.push(w.BATCH_PARTIAL_FAILURE);
    }

    await this.messageClient.replyText(replyToken, lines.join('\n'));
  }

  private async handleSummary(userId: string, replyToken: string): Promise<void> {
    const result = await this.getSummaryUseCase.execute({ userId });

    if (!result.ok) {
      await this.messageClient.replyText(replyToken, ReplyBuilder.buildError(result.error));
      return;
    }

    const text = ReplyBuilder.buildSummary(result.value);
    await this.messageClient.replyText(replyToken, text);
  }

  private async handleRecent(userId: string, replyToken: string): Promise<void> {
    const result = await this.getRecentUseCase.execute({ userId });

    if (!result.ok) {
      await this.messageClient.replyText(replyToken, ReplyBuilder.buildError(result.error));
      return;
    }

    const text = ReplyBuilder.buildRecentList(result.value);
    await this.messageClient.replyText(replyToken, text);
  }
}
