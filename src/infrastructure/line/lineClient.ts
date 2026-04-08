// ============================================================
// LINE Client Wrapper
// ============================================================
// Implements MessageClient port. Wraps @line/bot-sdk.

import { messagingApi } from '@line/bot-sdk';
import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { MessageClient } from '@/application/ports/messageClient';
import { LineApiError } from '@/domain/errors/appError';
import { config } from '@/config';
import { logger } from '@/shared/logger';

const { MessagingApiClient } = messagingApi;

export class LineClientWrapper implements MessageClient {
  private client: messagingApi.MessagingApiClient;

  constructor() {
    this.client = new MessagingApiClient({
      channelAccessToken: config.line.channelAccessToken,
    });
  }

  async replyText(replyToken: string, text: string): Promise<Result<void, LineApiError>> {
    return this.replyMessages(replyToken, [{ type: 'text', text }]);
  }

  async replyMessages(replyToken: string, messages: messagingApi.Message[]): Promise<Result<void, LineApiError>> {
    try {
      await this.client.replyMessage({
        replyToken,
        messages,
      });
      return ok(undefined);
    } catch (e: unknown) {
      logger.error('Failed to send LINE reply', { error: String(e), replyToken });
      
      // In @line/bot-sdk v9+, error handling can be specific, but standard try-catch is fine
      // LINE API errors might have specific structure, but we wrap it in our LineApiError
      return err(LineApiError.replyFailed(replyToken, e));
    }
  }

  async showLoading(userId: string, seconds: number = 5): Promise<Result<void, LineApiError>> {
    try {
      // It's safer to use fetch directly for experimental/new endpoints if SDK versions differ
      const response = await fetch('https://api.line.me/v2/bot/chat/loading/start', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${config.line.channelAccessToken}`
        },
        body: JSON.stringify({
          chatId: userId,
          loadingSeconds: seconds
        })
      });

      if (!response.ok) {
         throw new Error(`LINE API returned ${response.status} ${response.statusText}`);
      }

      return ok(undefined);
    } catch (e: unknown) {
      logger.error('Failed to show loading animation', { error: String(e), userId });
      return err(LineApiError.replyFailed('loading_animation', e));
    }
  }
}
