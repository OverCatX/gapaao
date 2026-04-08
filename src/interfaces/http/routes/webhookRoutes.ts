import { Router } from 'express';
import { middleware as lineMiddleware } from '@line/bot-sdk';
import { config } from '@/config';
import { webhookController } from '@/infrastructure/di/container';

const router = Router();

const lineConfig = {
  channelAccessToken: config.line.channelAccessToken,
  channelSecret: config.line.channelSecret,
};

// Webhook Route
// MUST use LINE's middleware here to validate signatures and parse body.
router.post(
  '/',
  lineMiddleware(lineConfig),
  (req, res, next) => webhookController.handle(req, res, next)
);

export { router as webhookRoutes };
