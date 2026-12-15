import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

describe("getApiBaseUrl", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.unstubAllEnvs();
    // @ts-expect-error test cleanup
    delete (globalThis as { window?: unknown }).window;
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("uses NEXT_PUBLIC_API_BASE_URL when set", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:8765/");
    const { getApiBaseUrl, resetApiBaseUrlCache } = await import("./api");
    resetApiBaseUrlCache();
    await expect(getApiBaseUrl()).resolves.toBe("http://127.0.0.1:8765");
  });

  it("defaults to loopback FastAPI when env unset", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "");
    const { getApiBaseUrl, resetApiBaseUrlCache } = await import("./api");
    resetApiBaseUrlCache();
    await expect(getApiBaseUrl()).resolves.toBe("http://127.0.0.1:8765");
  });

  it("prefers Electron bridge over env", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://env-should-not-win:9");
    (globalThis as unknown as { window: { clipforge: { getBackendUrl: () => Promise<string> } } }).window = {
      clipforge: {
        getBackendUrl: async () => "http://127.0.0.1:9999/",
      },
    };
    const { getApiBaseUrl, resetApiBaseUrlCache } = await import("./api");
    resetApiBaseUrlCache();
    await expect(getApiBaseUrl()).resolves.toBe("http://127.0.0.1:9999");
  });
});