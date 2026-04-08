// Infrastructure layer implements this (e.g. LINE messaging API wrapper)
// Application layer uses this to send replies.

import type { Result } from '@/shared/result';
import type { LineApiError } from '@/domain/errors/appError';

export interface MessageClient {
  /**
   * Send a single text message reply
   */
  replyText(replyToken: string, text: string): Promise<Result<void, LineApiError>>;
  
  /**
   * Send multiple messages in a single reply (e.g. text + flex message)
   * Note: The structure of 'messages' will be defined by the concrete implementation,
   * but for the port we can keep it as an array of unknown or define a generic type.
   * For simplicity here, we'll assume the infrastructure layer handles the translation
   * or we pass specific payload types if we introduce Flex Messages.
   * We can type it as 'any' or 'Record<string, unknown>' here, or define a basic type.
   */
  replyMessages(replyToken: string, messages: any[]): Promise<Result<void, LineApiError>>;

  /**
   * Show a loading animation in the user's chat for a specified number of seconds (1-60)
   */
  showLoading(userId: string, seconds?: number): Promise<Result<void, LineApiError>>;
}
