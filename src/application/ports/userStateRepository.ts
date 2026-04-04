import type { Result } from '@/shared/result';
import type { UserState, PendingAction } from '@/domain/entities/userState';
import type { DatabaseError } from '@/domain/errors/appError';

export interface UserStateRepository {
  /**
   * Retrieve the current user state.
   * Returns null if no state exists or state has expired (>5 min).
   */
  get(userId: string): Promise<Result<UserState | null, DatabaseError>>;

  /**
   * Upsert (create or replace) the user's pending state.
   */
  set(
    userId: string,
    action: PendingAction,
    data?: Record<string, unknown>
  ): Promise<Result<UserState, DatabaseError>>;

  /**
   * Clear all pending state for the user.
   */
  clear(userId: string): Promise<Result<void, DatabaseError>>;
}
