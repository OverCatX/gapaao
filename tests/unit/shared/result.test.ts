import { describe, it, expect } from 'vitest';
import {
  ok,
  err,
  isOk,
  isErr,
  mapResult,
  flatMapResult,
  tryCatch,
  tryCatchAsync,
} from '@/shared/result';

describe('Result Pattern', () => {
  describe('ok()', () => {
    it('creates a success result with value', () => {
      const result = ok(42);
      expect(result.ok).toBe(true);
      if (result.ok) expect(result.value).toBe(42);
    });

    it('works with string, object, null', () => {
      expect(ok('hello').ok).toBe(true);
      expect(ok({ a: 1 }).ok).toBe(true);
      expect(ok(null).ok).toBe(true);
    });
  });

  describe('err()', () => {
    it('creates a failure result with error', () => {
      const error = new Error('something failed');
      const result = err(error);
      expect(result.ok).toBe(false);
      if (!result.ok) expect(result.error).toBe(error);
    });
  });

  describe('isOk() / isErr()', () => {
    it('isOk returns true for success', () => {
      expect(isOk(ok(1))).toBe(true);
      expect(isOk(err(new Error()))).toBe(false);
    });

    it('isErr returns true for failure', () => {
      expect(isErr(err(new Error()))).toBe(true);
      expect(isErr(ok(1))).toBe(false);
    });
  });

  describe('mapResult()', () => {
    it('transforms value when ok', () => {
      const result = mapResult(ok(5), (n: number) => n * 2);
      expect(result).toEqual(ok(10));
    });

    it('passes error through when err', () => {
      const error = new Error('fail');
      const result = mapResult(err(error), (n: number) => n * 2);
      expect(result).toEqual(err(error));
    });
  });

  describe('flatMapResult()', () => {
    it('chains ok results', () => {
      const result = flatMapResult(ok(5), (n: number) => ok(n + 1));
      expect(result).toEqual(ok(6));
    });

    it('short-circuits on err', () => {
      const error = new Error('fail');
      const result = flatMapResult(err(error), (n: number) => ok(n + 1));
      expect(result).toEqual(err(error));
    });

    it('returns inner err if fn returns err', () => {
      const innerErr = new Error('inner fail');
      const result = flatMapResult(ok(5), (_) => err(innerErr));
      expect(result).toEqual(err(innerErr));
    });
  });

  describe('tryCatch()', () => {
    it('returns ok when function succeeds', () => {
      const result = tryCatch(() => 42, (e) => e as Error);
      expect(result).toEqual(ok(42));
    });

    it('returns err when function throws', () => {
      const result = tryCatch(
        () => { throw new Error('oops'); },
        (e) => e as Error
      );
      expect(result.ok).toBe(false);
      if (!result.ok) expect(result.error.message).toBe('oops');
    });
  });

  describe('tryCatchAsync()', () => {
    it('returns ok for resolved promise', async () => {
      const result = await tryCatchAsync(() => Promise.resolve('data'), (e) => e as Error);
      expect(result).toEqual(ok('data'));
    });

    it('returns err for rejected promise', async () => {
      const result = await tryCatchAsync(
        () => Promise.reject(new Error('async fail')),
        (e) => e as Error
      );
      expect(result.ok).toBe(false);
      if (!result.ok) expect(result.error.message).toBe('async fail');
    });
  });
});
