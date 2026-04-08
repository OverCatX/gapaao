// ============================================================
// Express App Setup
// ============================================================
// Configures Middlewares, Routes, and Error Handlers.

import express from 'express';
import { logger } from '@/shared/logger';
import { apiRouter } from './routes';

const app = express();

// Set up all application routes
app.use('/', apiRouter);

// Generic Error Handler (must be the last middleware)
app.use((err: Error, req: express.Request, res: express.Response, next: express.NextFunction) => {
  logger.error('Unhandled Express Error', { error: err.stack });
  res.status(500).send('Internal Server Error');
});

export { app };
