// ============================================================
// Dependency Injection Container
// ============================================================
// Manually wires up the application dependencies.
// In a larger app, we might use a library like Awilix or TSyringe.

import { prisma } from '@/infrastructure/database/prismaClient';
import { PrismaTransactionRepository } from '@/infrastructure/database/transactionRepo';
import { PrismaUserStateRepository } from '@/infrastructure/database/userStateRepo';
import { LineClientWrapper } from '@/infrastructure/line/lineClient';
import { MessageParser } from '@/parser/messageParser';

import { RecordTransactionUseCase } from '@/application/usecases/recordTransaction';
import { GetSummaryUseCase } from '@/application/usecases/getSummary';
import { GetRecentTransactionsUseCase } from '@/application/usecases/getRecentTransactions';
import { WebhookOrchestrator } from '@/application/services/webhookOrchestrator';

import { WebhookController } from '@/interfaces/http/controllers/webhookController';

// 1. Repositories
const transactionRepo = new PrismaTransactionRepository(prisma);
const userStateRepo = new PrismaUserStateRepository(prisma);

// 2. Infrastructure Services
const messageClient = new LineClientWrapper();
const messageParser = new MessageParser();

// 3. Use Cases
const recordTxUseCase = new RecordTransactionUseCase(transactionRepo);
const getSummaryUseCase = new GetSummaryUseCase(transactionRepo);
const getRecentUseCase = new GetRecentTransactionsUseCase(transactionRepo);

// 4. Orchestrators
const webhookOrchestrator = new WebhookOrchestrator(
  userStateRepo,
  recordTxUseCase,
  getSummaryUseCase,
  getRecentUseCase,
  messageClient,
  messageParser
);

// 5. Controllers
export const webhookController = new WebhookController(webhookOrchestrator);
