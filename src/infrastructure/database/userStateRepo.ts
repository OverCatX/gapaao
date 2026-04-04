// State is ephemeral — auto-cleared when older than STATE_TIMEOUT_MS.

import { ok, err } from '@/shared/result';
import type { Result } from '@/shared/result';
import type { PrismaClient } from '@prisma-client';
import { Prisma } from '@prisma-client';

import { DatabaseError } from '@/domain/errors/appError';
import type { UserState, PendingAction } from '@/domain/entities/userState';
import type { UserStateRepository } from '@/application/ports/userStateRepository';
import { STATE_TIMEOUT_MS } from '@/shared/constants';
import { logger } from '@/shared/logger';

export class PrismaUserStateRepository implements UserStateRepository {
  constructor(private readonly db: PrismaClient) {}

  async get(userId: string): Promise<Result<UserState | null, DatabaseError>> {
    try {
      const row = await this.db.userState.findUnique({ where: { userId } });

      if (!row) return ok(null);

      // Auto-expire: if state is older than timeout, treat as cleared
      const ageMs = Date.now() - row.updatedAt.getTime();
      if (ageMs > STATE_TIMEOUT_MS) {
        logger.debug('UserState expired — clearing', { userId, ageMs });
        // Fire-and-forget clear (best effort)
        void this.db.userState.delete({ where: { userId } }).catch(() => null);
        return ok(null);
      }

      return ok(this.toDomain(row));
    } catch (e: unknown) {
      logger.error('UserState.get failed', { userId, error: String(e) });
      return err(DatabaseError.queryFailed('userState.get', e));
    }
  }

  async set(
    userId: string,
    action: PendingAction,
    data?: Record<string, unknown>
  ): Promise<Result<UserState, DatabaseError>> {
    try {
      const row = await this.db.userState.upsert({
        where: { userId },
        create: {
          // Ensure the User row exists
          user: {
            connectOrCreate: {
              where:  { id: userId },
              create: { id: userId },
            },
          },
          pendingAction: action,
          pendingData: data !== undefined ? (data as Prisma.InputJsonValue) : Prisma.JsonNull,
        },
        update: {
          pendingAction: action,
          pendingData: data !== undefined ? (data as Prisma.InputJsonValue) : Prisma.JsonNull,
        },

      });

      return ok(this.toDomain(row));
    } catch (e: unknown) {
      logger.error('UserState.set failed', { userId, action, error: String(e) });
      return err(DatabaseError.queryFailed('userState.set', e));
    }
  }


  async clear(userId: string): Promise<Result<void, DatabaseError>> {
    try {
      // deleteMany instead of delete — no error if row doesn't exist
      await this.db.userState.deleteMany({ where: { userId } });
      return ok(undefined);
    } catch (e: unknown) {
      logger.error('UserState.clear failed', { userId, error: String(e) });
      return err(DatabaseError.queryFailed('userState.clear', e));
    }
  }

  private toDomain(row: {
    userId: string;
    pendingAction: string | null;
    pendingData: unknown;
    updatedAt: Date;
  }): UserState {
    return {
      userId: row.userId,
      pendingAction: (row.pendingAction as PendingAction) ?? null,
      pendingData: row.pendingData as Record<string, unknown> | undefined,
      updatedAt: row.updatedAt,
    };
  }
}
