// ============================================================
// ParseStrategy Interface
// ============================================================
// Each parser strategy handles one specific message pattern.
// The MessageParser chains them together until one matches.

import type { Result } from '@/shared/result';
import type { Command } from '@/domain/values/parseResult';
import type { AppError } from '@/domain/errors/appError';

export interface ParseStrategy {
  /**
   * Quick pre-check: returns false immediately if this strategy
   * definitely cannot handle the text (avoids expensive regex).
   */
  canParse(text: string): boolean;

  /**
   * Attempt to parse the text into a Command.
   * Returns null if the text doesn't match (try next strategy).
   * Returns Result<Command> if matched (ok or err).
   */
  parse(text: string): Result<Command, AppError> | null;
}
