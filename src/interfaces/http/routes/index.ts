import { Router } from 'express';
import { healthRoutes } from './healthRoutes';
import { webhookRoutes } from './webhookRoutes';

const router = Router();

router.use('/health', healthRoutes);
router.use('/webhook', webhookRoutes);

export { router as apiRouter };
