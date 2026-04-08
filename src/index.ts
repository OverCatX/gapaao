import { app } from '@/interfaces/http/app';
import { connectDatabase, disconnectDatabase } from '@/infrastructure/database/prismaClient';
import { config } from '@/config';
import { logger } from '@/shared/logger';

async function bootstrap() {
  try {
    // 1. Initialize databases and external connections
    await connectDatabase();

    // 2. Start HTTP server
    const port = config.server.port;
    const server = app.listen(port, () => {
      logger.info(`Server listening on port ${port}`, { 
        env: config.server.nodeEnv, 
        webhookUrl: `http://localhost:${port}/webhook` 
      });
    });

    // 3. Graceful setup
    const gracefulShutdown = async (signal: string) => {
      logger.info(`Received ${signal}, shutting down gracefully...`);
      
      server.close(async () => {
        logger.info('HTTP server closed');
        await disconnectDatabase();
        process.exit(0);
      });

      // Force close if taking too long
      setTimeout(() => {
        logger.error('Could not close connections in time, forcefully shutting down');
        process.exit(1);
      }, 10000);
    };

    process.on('SIGTERM', () => gracefulShutdown('SIGTERM'));
    process.on('SIGINT', () => gracefulShutdown('SIGINT'));

  } catch (error) {
    logger.error('Failed to start application', { error: String(error) });
    process.exit(1);
  }
}

// Start the application
void bootstrap();
