import { PrismaClient } from '@prisma-client';


import { logger } from '@/shared/logger';

declare global {
  // eslint-disable-next-line no-var
  var __prismaInstance: PrismaClient | undefined;
}

import { config } from '@/config';

function createPrismaClient(): PrismaClient {
  return new PrismaClient({
    datasourceUrl: config.database.url,
    log: [
      { emit: 'event', level: 'query' },
      { emit: 'event', level: 'error' },
      { emit: 'event', level: 'warn' },
    ],
  });
}

// In development: reuse across hot reloads via global
// In production: create once and never recreate
export const prisma: PrismaClient =
  global.__prismaInstance ?? createPrismaClient();

if (process.env.NODE_ENV !== 'production') {
  global.__prismaInstance = prisma;
}


/** Call once at startup to verify DB connectivity */
export async function connectDatabase(): Promise<void> {
  await prisma.$connect();
  logger.info('Database connected successfully');
}

/** Call on graceful shutdown */
export async function disconnectDatabase(): Promise<void> {
  await prisma.$disconnect();
  logger.info('Database disconnected');
}
