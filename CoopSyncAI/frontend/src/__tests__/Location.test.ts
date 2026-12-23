import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { getFreshLocation } from '../location';

const request = vi.fn();
const read = () => getFreshLocation(100, new AbortController().signal, vi.fn());
const fix = (accuracy: number, age = 0) => (success: PositionCallback) =>
  success({ coords: { latitude: 1, longitude: 2, accuracy }, timestamp: Date.now() - age } as GeolocationPosition);

beforeEach(() => {
  vi.useFakeTimers();
  request.mockReset();
  vi.stubGlobal('navigator', { geolocation: { getCurrentPosition: request } });
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it('ignores coarse and stale fixes and requests a new fix for each scan', async () => {
  request.mockImplementationOnce(fix(146)).mockImplementationOnce(fix(8, 30000))
    .mockImplementationOnce(fix(12)).mockImplementationOnce(fix(9));
  const first = read();
  await vi.runAllTimersAsync();
  expect((await first).accuracy).toBe(12);
  expect((await read()).accuracy).toBe(9);
  expect(request).toHaveBeenCalledTimes(4);
});

it('reports the best real reading when none meets the limit', async () => {
  request.mockImplementationOnce(fix(127)).mockImplementation(fix(146));
  const result = expect(read()).rejects.toThrow(/127 m.*100 m/);
  await vi.runAllTimersAsync();
  await result;
  expect(request).toHaveBeenCalledTimes(6);
});

it('stops immediately when permission is denied', async () => {
  request.mockImplementation((_success, error) => error({ code: 1 }));
  await expect(read()).rejects.toThrow(/permission denied/);
  expect(request).toHaveBeenCalledTimes(1);
});
