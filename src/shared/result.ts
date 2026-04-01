// ============================================================
// Result<T, E> — Railway-Oriented Error Handling
// ============================================================
// Every operation that can fail returns Result instead of throwing.
// This makes error handling explicit and type-safe.

export type Result<T, E = Error> =
  | { ok: true; value: T }
  | { ok: false; error: E };

/** Create a success result */
export function ok<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

/** Create a failure result */
export function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

/** Type guard: check if result is success */
export function isOk<T, E>(result: Result<T, E>): result is { ok: true; value: T } {
  return result.ok === true;
}

/** Type guard: check if result is failure */
export function isErr<T, E>(result: Result<T, E>): result is { ok: false; error: E } {
  return result.ok === false;
}

/** Transform the value inside a Result if it's ok, pass through error if not */
export function mapResult<T, U, E>(
  result: Result<T, E>,
  fn: (value: T) => U
): Result<U, E> {
  if (result.ok) {
    return ok(fn(result.value));
  }
  return result;
}

/** Chain Results: if ok, apply fn that returns a new Result */
export function flatMapResult<T, U, E>(
  result: Result<T, E>,
  fn: (value: T) => Result<U, E>
): Result<U, E> {
  if (result.ok) {
    return fn(result.value);
  }
  return result;
}

/** Wrap a function that may throw into a Result */
export function tryCatch<T>(fn: () => T, mapError: (e: unknown) => Error): Result<T, Error> {
  try {
    return ok(fn());
  } catch (e) {
    return err(mapError(e));
  }
}

/** Wrap an async function that may throw into a Result */
export async function tryCatchAsync<T>(
  fn: () => Promise<T>,
  mapError: (e: unknown) => Error
): Promise<Result<T, Error>> {
  try {
    return ok(await fn());
  } catch (e) {
    return err(mapError(e));
  }
}
