// ============================================================
// Webhook Controller (HTTP Layer)
// ============================================================
// Handles incoming HTTP requests from LINE.

import { Request, Response, NextFunction } from 'express';
import { WebhookEvent, MessageEvent } from '@line/bot-sdk';
import { WebhookOrchestrator } from '@/application/services/webhookOrchestrator';
import { logger } from '@/shared/logger';

export class WebhookController {
  constructor(private readonly orchestrator: WebhookOrchestrator) {}

  /**
   * Main handler for the /webhook endpoint.
   * Promotes safe async/await, proper error pushing to middleware.
   */
  async handle(req: Request, res: Response, next: NextFunction): Promise<void> {
    try {
      const events: WebhookEvent[] = req.body.events;

      if (!events || !Array.isArray(events)) {
        res.status(400).json({ error: 'Bad Request: invalid events array' });
        return;
      }

      // Await processing to ensure execution context isn't lost 
      // (crucial if deploying on Serverless like Lambda/Vercel)
      await Promise.all(events.map((event) => this.processEvent(event)));

      res.status(200).json({ status: 'success' });
    } catch (e: unknown) {
      logger.error('Critical error in webhook handler', { error: String(e) });
      next(e); // Propagate to Global Error Middleware
    }
  }

  private async processEvent(event: WebhookEvent): Promise<void> {
    try {
      const webhookEventId = event.webhookEventId;

      switch (event.type) {
        case 'message':
          await this.handleMessageEvent(event as MessageEvent, webhookEventId);
          break;
        case 'follow':
          await this.orchestrator.handleFollow(event.source.userId!, event.replyToken);
          break;
        default:
          logger.debug('Ignored unhandled event type', { eventType: event.type });
          break;
      }
    } catch (e: unknown) {
      logger.error('Error processing webhook event', { error: String(e), event });
    }
  }

  private async handleMessageEvent(event: MessageEvent, webhookEventId: string): Promise<void> {
    const userId = event.source.userId;
    const replyToken = event.replyToken;

    if (!userId) {
      logger.warn('Received message event without userId');
      return;
    }

    if (event.message.type === 'text') {
      await this.orchestrator.handleTextMessage(
        userId,
        event.message.text,
        replyToken,
        webhookEventId
      );
    } else {
      await this.orchestrator.handleNonText(replyToken);
    }
  }
}
