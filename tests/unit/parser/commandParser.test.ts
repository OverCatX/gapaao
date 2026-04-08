import { describe, it, expect } from 'vitest';
import { CommandParser } from '@/parser/strategies/commandParser';

const parser = new CommandParser();

describe('CommandParser (regex)', () => {
  it('exact English help is case-insensitive (iu flag)', () => {
    const r = parser.parse('HeLp');
    expect(r).not.toBeNull();
    if (!r?.ok) throw new Error('expected ok');
    expect(r.value.command.type).toBe('help');
    expect(r.value.matchedPattern).toBe('help-keyword');
  });

  it('blocking prefix: ใช้จ่าย… does not match loose summary regex (parse yields null)', () => {
    expect(parser.parse('ใช้จ่ายดูสรุป')).toBeNull();
  });

  it('? alone is exact help', () => {
    const r = parser.parse('?');
    if (!r?.ok) throw new Error('expected ok');
    expect(r.value.command.type).toBe('help');
  });
});
