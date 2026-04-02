// ============================================================
// Domain Entity: UserState
// ============================================================

export type PendingAction = 'awaiting_amount' | 'confirm_delete' | null;

export interface UserState {
  userId: string;
  pendingAction: PendingAction;
  pendingData?: Record<string, unknown>;
  updatedAt: Date;
}
