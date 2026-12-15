# Next.js Frontend Shell Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the Vite React SPA with a Next.js 15 App Router web frontend that preserves ClipForge screens and talks to the existing FastAPI backend on `127.0.0.1:8765`.

**Architecture:** Convert `frontend/` in place to Next.js App Router (no `src/` directory). Shared chrome and API-backed workspace state live in a client `WorkspaceShell` + React context. Route `app/**/page.tsx` files render existing page components as Client Components. API base URL comes from `NEXT_PUBLIC_API_BASE_URL` (default `http://127.0.0.1:8765`); Vite’s `/api` proxy is removed in favor of CORS. Electron packaging stays stale.

**Tech Stack:** Next.js 15 (App Router), React (peer required by Next 15), TypeScript, Tailwind CSS v3, Vitest + Testing Library, FastAPI CORS defaults, existing `@/lib/api` client.

## Global Constraints

- Next.js 15 App Router only; no Pages Router.
- Keep FastAPI API contract unchanged (CORS default string may gain `:3000` origins).
- Client-side fetches only — no SSR/RSC data loading from FastAPI.
- No Gemini, Remotion, or Electron packaging work in this slice.
- Preserve existing visual system / Tailwind CSS variables; no UI redesign.
- Default API base: `http://127.0.0.1:8765` when `NEXT_PUBLIC_API_BASE_URL` is unset.
- Dev: FastAPI on `8765`, `next dev` on `3000`.
- Pin Tailwind to v3 (`tailwindcss@^3`) to match current `tailwind.config.js` / CSS variables setup.
- Use React version required by Next 15 peers; keep Client Component patterns from today’s UI.
- Do not merge unfinished feature branches (prompted-find, follow-subject) in this slice.
- Product paths follow the approved spec: `frontend/app/`, `frontend/components/`, `frontend/lib/` (no `src/`).

## File map

| File | Responsibility |
| --- | --- |
| `frontend/package.json` | Next scripts/deps; drop Vite |
| `frontend/next.config.ts` | Next config; optional `/api` rewrite not required if absolute API URL + CORS |
| `frontend/tsconfig.json` | Next + `@/*` → `./*` |
| `frontend/vitest.config.ts` | Vitest jsdom + `@` alias (replaces Vite vitest config) |
| `frontend/tailwind.config.js` | Content globs for `app/`, `components/`, `lib/` |
| `frontend/app/globals.css` | Port of `src/index.css` |
| `frontend/app/layout.tsx` | Root HTML, fonts/CSS, wrap with WorkspaceShell |
| `frontend/app/page.tsx` | Dashboard route |
| `frontend/app/media/page.tsx` | Media Library |
| `frontend/app/studio/page.tsx` | Project Studio (`?project=`) |
| `frontend/app/queue/page.tsx` | Render Queue |
| `frontend/app/analysis/page.tsx` | AI Analysis (`?asset=`) |
| `frontend/app/campaigns/page.tsx` | Phase placeholder |
| `frontend/app/analytics/page.tsx` | Phase placeholder |
| `frontend/components/WorkspaceShell.tsx` | Nav chrome, backend error banner, capabilities footer |
| `frontend/components/WorkspaceProvider.tsx` | Shared fetch state + navigation helpers |
| `frontend/components/ui/*` | Port from `src/components/ui` |
| `frontend/components/CaptionOverlay.tsx` | Port |
| `frontend/lib/api.ts` | `NEXT_PUBLIC_API_BASE_URL` + Electron bridge + default base |
| `frontend/lib/types.ts` | Port (+ Window clipforge types) |
| `frontend/lib/utils.ts` | Port |
| `frontend/pages/*.tsx` | Ported screen components (Client Components) |
| `frontend/lib/api.test.ts` | Unit tests for base URL resolution |
| `frontend/App.test.tsx` / `pages/AnalysisPage.test.tsx` | Updated paths + Next router mocks |
| `backend/app/core/config.py` | CORS defaults include `:3000` |
| `scripts/dev.ps1`, `README.md`, `e2e/*` | Port 3000 / Next wording |
| `desktop/README.md` or `desktop/package.json` comment | Mark Electron/Vite wiring stale |
| Remove | `vite.config.ts`, `index.html`, `src/main.tsx`, `src/App.tsx`, `src/vite-env.d.ts`, Vite deps |

---

### Task 1: API base URL for Next (TDD)

**Files:**
- Create: `frontend/lib/api.ts` (initial port of `frontend/src/lib/api.ts` with env change)
- Create: `frontend/lib/types.ts` (copy from `frontend/src/lib/types.ts`)
- Create: `frontend/lib/api.test.ts`
- Test: `frontend/lib/api.test.ts`

**Interfaces:**
- Consumes: `process.env.NEXT_PUBLIC_API_BASE_URL`, optional `window.clipforge.getBackendUrl`
- Produces:
  - `getApiBaseUrl(): Promise<string>`
  - `resetApiBaseUrlCache(): void` (test helper; clear module cache)
  - `resolveApiUrl(path: string, baseUrl: string): string`
  - `api` object — same methods/signatures as today’s `frontend/src/lib/api.ts`

- [ ] **Step 1: Write the failing tests**

Create `frontend/lib/api.test.ts`:

```ts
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend; npx vitest run lib/api.test.ts`  
(If Vitest is not yet configured for the new path, run against a temporary copy under `src/` first, or install/configure Vitest in Task 1 Step 3 before re-running — preferred: add a minimal `vitest.config.ts` in Step 3 that aliases `@` and includes `lib/**/*.test.ts`.)

Expected: FAIL — module path / `resetApiBaseUrlCache` / wrong default (`""` from old Vite behavior).

- [ ] **Step 3: Implement `lib/api.ts` + minimal Vitest config**

Copy `frontend/src/lib/types.ts` → `frontend/lib/types.ts` unchanged.

Create `frontend/vitest.config.ts`:

```ts
import path from "path";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./"),
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./test/setup.ts",
    include: ["**/*.test.{ts,tsx}"],
  },
});
```

Create `frontend/test/setup.ts`:

```ts
import "@testing-library/jest-dom";
```

Create `frontend/lib/api.ts` by porting `frontend/src/lib/api.ts` with these changes:

```ts
let cachedBaseUrl: string | null = null;

export function resetApiBaseUrlCache(): void {
  cachedBaseUrl = null;
}

export async function getApiBaseUrl(): Promise<string> {
  if (cachedBaseUrl !== null) return cachedBaseUrl;
  if (typeof window !== "undefined" && window.clipforge?.getBackendUrl) {
    try {
      cachedBaseUrl = (await window.clipforge.getBackendUrl()).replace(/\/$/, "");
      return cachedBaseUrl;
    } catch {
      cachedBaseUrl = "http://127.0.0.1:8765";
      return cachedBaseUrl;
    }
  }
  const envBase = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (envBase && envBase.trim()) {
    cachedBaseUrl = envBase.replace(/\/$/, "");
    return cachedBaseUrl;
  }
  cachedBaseUrl = "http://127.0.0.1:8765";
  return cachedBaseUrl;
}
```

Keep `resolveApiUrl`, `apiFetch`, and the full `api` object identical to today’s file (only import path for types becomes `./types`).

Do **not** delete `src/lib/api.ts` yet — dual paths until later tasks migrate imports.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend; npx vitest run lib/api.test.ts`  
Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/lib/api.ts frontend/lib/types.ts frontend/lib/api.test.ts frontend/vitest.config.ts frontend/test/setup.ts
git commit -m "feat(frontend): resolve API base URL for Next.js env"
```

---

### Task 2: Scaffold Next.js App Router shell

**Files:**
- Modify: `frontend/package.json`
- Create: `frontend/next.config.ts`
- Create: `frontend/app/layout.tsx`
- Create: `frontend/app/page.tsx`
- Create: `frontend/app/globals.css` (port `src/index.css`)
- Modify: `frontend/tsconfig.json`
- Modify: `frontend/tailwind.config.js`
- Modify: `frontend/components.json` (css path)
- Keep: `frontend/postcss.config.js`

**Interfaces:**
- Consumes: Next 15, Tailwind v3, existing CSS variables
- Produces: `npm run dev` serves `http://127.0.0.1:3000` with a placeholder home page; `npm run build` does not require backend

- [ ] **Step 1: Update package.json dependencies and scripts**

Replace scripts and deps so Vite is no longer the app runner (Vitest may still use `@vitejs/plugin-react`):

```json
{
  "name": "clipforge-frontend",
  "private": true,
  "version": "0.1.0",
  "scripts": {
    "dev": "next dev -H 127.0.0.1 -p 3000",
    "build": "next build",
    "start": "next start -H 127.0.0.1 -p 3000",
    "test": "vitest run",
    "test:watch": "vitest",
    "typecheck": "tsc --noEmit"
  },
  "dependencies": {
    "class-variance-authority": "^0.7.1",
    "clsx": "^2.1.1",
    "lucide-react": "^0.469.0",
    "next": "^15.1.0",
    "react": "^19.0.0",
    "react-dom": "^19.0.0",
    "tailwind-merge": "^2.6.0"
  },
  "devDependencies": {
    "@testing-library/jest-dom": "^6.6.3",
    "@testing-library/react": "^16.1.0",
    "@types/node": "^22.10.2",
    "@types/react": "^19.0.0",
    "@types/react-dom": "^19.0.0",
    "@vitejs/plugin-react": "^4.3.4",
    "autoprefixer": "^10.4.20",
    "jsdom": "^25.0.1",
    "postcss": "^8.4.49",
    "tailwindcss": "^3.4.17",
    "typescript": "^5.7.2",
    "vitest": "^2.1.8"
  }
}
```

Run: `cd frontend; npm install`  
Expected: lockfile updates; no Vite package required for the app.

- [ ] **Step 2: Add Next config and TypeScript**

`frontend/next.config.ts`:

```ts
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
};

export default nextConfig;
```

Replace `frontend/tsconfig.json` with Next defaults + `@/*`:

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["dom", "dom.iterable", "esnext"],
    "allowJs": false,
    "skipLibCheck": true,
    "strict": true,
    "noEmit": true,
    "esModuleInterop": true,
    "module": "esnext",
    "moduleResolution": "bundler",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "jsx": "preserve",
    "incremental": true,
    "plugins": [{ "name": "next" }],
    "baseUrl": ".",
    "paths": { "@/*": ["./*"] },
    "types": ["vitest/globals", "@testing-library/jest-dom"],
    "noUnusedLocals": false,
    "noUnusedParameters": false
  },
  "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx", ".next/types/**/*.ts"],
  "exclude": ["node_modules", "src"]
}
```

- [ ] **Step 3: Port CSS and add minimal app routes**

Copy `frontend/src/index.css` → `frontend/app/globals.css` unchanged.

Update `frontend/tailwind.config.js` content:

```js
content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./pages/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
```

Update `frontend/components.json` css to `"app/globals.css"`.

`frontend/app/layout.tsx`:

```tsx
import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ClipForge AI",
  description: "Local Clipping Studio",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
```

`frontend/app/page.tsx` (temporary smoke placeholder until Task 5):

```tsx
export default function HomePage() {
  return <main className="p-8 text-foreground">ClipForge Next shell</main>;
}
```

- [ ] **Step 4: Verify Next builds without backend**

Run:

```powershell
cd frontend
npm run typecheck
npm run build
```

Expected: typecheck clean; `next build` succeeds without FastAPI running.

Smoke (optional): `npm run dev` then open `http://127.0.0.1:3000` — see “ClipForge Next shell”.

- [ ] **Step 5: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/next.config.ts frontend/tsconfig.json frontend/tailwind.config.js frontend/components.json frontend/app frontend/postcss.config.js
git commit -m "feat(frontend): scaffold Next.js App Router shell"
```

---

### Task 3: Port UI primitives, pages, and CaptionOverlay

**Files:**
- Create: `frontend/components/ui/{button,badge,card,input,progress}.tsx` (copy from `src/components/ui`)
- Create: `frontend/components/CaptionOverlay.tsx`
- Create: `frontend/lib/utils.ts`
- Create: `frontend/pages/{DashboardPage,MediaLibraryPage,StudioPage,RenderQueuePage,AnalysisPage,UpcomingPhasePage}.tsx`
- Create: `frontend/pages/AnalysisPage.test.tsx` (copy; fix imports only if needed)

**Interfaces:**
- Consumes: `@/lib/utils`, `@/lib/types`, `@/lib/api`, `@/components/ui/*`
- Produces: same exported page components and props as today (no router wiring yet)

- [ ] **Step 1: Copy files into the new tree**

Copy verbatim (adjust relative imports only if they break — prefer `@/`):

- `src/lib/utils.ts` → `lib/utils.ts`
- `src/components/ui/*` → `components/ui/*`
- `src/components/CaptionOverlay.tsx` → `components/CaptionOverlay.tsx`
- `src/pages/*.tsx` → `pages/*.tsx` (including `AnalysisPage.test.tsx`)

Ensure no file still imports `import.meta.env`.

- [ ] **Step 2: Point AnalysisPage test at new api module**

`pages/AnalysisPage.test.tsx` should mock `@/lib/api` (already does). Run:

```powershell
cd frontend
npx vitest run pages/AnalysisPage.test.tsx
```

Expected: PASS (same assertions as before). If React 19 peer warnings appear, fix Testing Library render only if tests fail.

- [ ] **Step 3: Commit**

```bash
git add frontend/components frontend/lib/utils.ts frontend/pages
git commit -m "feat(frontend): port UI primitives and screen components to Next tree"
```

---

### Task 4: WorkspaceProvider + WorkspaceShell navigation

**Files:**
- Create: `frontend/components/WorkspaceProvider.tsx`
- Create: `frontend/components/WorkspaceShell.tsx`
- Create: `frontend/components/WorkspaceShell.test.tsx`
- Modify: `frontend/app/layout.tsx` to wrap children with shell

**Interfaces:**
- Consumes: `api`, `getApiBaseUrl`, lucide icons, `Badge`, Next `Link` / `usePathname` / `useRouter` / `useSearchParams`
- Produces:
  - `WorkspaceProvider({ children })` context value:

```ts
type WorkspaceContextValue = {
  apiBaseUrl: string;
  capabilities: SystemCapabilities | null;
  profiles: EditingProfile[];
  dashboard: DashboardSummary | null;
  media: MediaAsset[];
  projects: Project[];
  renders: RenderJob[];
  loading: boolean;
  backendError: string | null;
  refreshAll: () => Promise<void>;
  selectedProjectId: string | null;
  setSelectedProjectId: (id: string | null) => void;
  analysisAssetId: string | null;
  setAnalysisAssetId: (id: string | null) => void;
  handleCreateProjectWithAsset: (asset: MediaAsset) => Promise<void>;
  goStudio: (projectId?: string) => void;
  goAnalysis: (assetId?: string) => void;
  goQueue: () => void;
};
export function useWorkspace(): WorkspaceContextValue;
```

  - `WorkspaceShell({ children })` — aside nav + error banner + `{children}`
  - Nav paths: `/`, `/media`, `/studio`, `/queue`, `/analysis`, `/campaigns`, `/analytics`

- [ ] **Step 1: Write the failing shell test**

Create `frontend/components/WorkspaceShell.test.tsx`:

```tsx
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { WorkspaceProvider } from "@/components/WorkspaceProvider";
import { WorkspaceShell } from "@/components/WorkspaceShell";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("@/lib/api", () => ({
  getApiBaseUrl: vi.fn(async () => "http://127.0.0.1:8765"),
  api: {
    getCapabilities: vi.fn(async () => ({
      encoders: { recommended: "h264_nvenc" },
      gpus: [{ name: "GPU" }],
    })),
    getProfiles: vi.fn(async () => ({ profiles: [] })),
    getDashboard: vi.fn(async () => ({
      metrics: {
        total_projects: 0,
        total_media_assets: 0,
        generated_clips: 0,
        approved_clips: 0,
        rejected_clips: 0,
        processing_jobs: 0,
        completed_renders: 0,
        active_campaigns: 0,
        total_views: 0,
        estimated_earnings_usd: 0,
        confirmed_earnings_usd: 0,
      },
      storage: {
        data_dir: "C:/data",
        app_data_bytes: 0,
        exports_bytes: 0,
        thumbnails_bytes: 0,
        disk_free_gb: 1,
        disk_total_gb: 2,
      },
      recent_activity: [],
    })),
    listMedia: vi.fn(async () => []),
    listProjects: vi.fn(async () => []),
    listRenders: vi.fn(async () => []),
    createProject: vi.fn(),
  },
}));

describe("WorkspaceShell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders primary nav links for ClipForge routes", async () => {
    render(
      <WorkspaceProvider>
        <WorkspaceShell>
          <div>child</div>
        </WorkspaceShell>
      </WorkspaceProvider>
    );
    await waitFor(() => {
      expect(screen.getByText("ClipForge AI")).toBeInTheDocument();
    });
    expect(screen.getByRole("navigation", { name: /primary navigation/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /dashboard/i })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: /media library/i })).toHaveAttribute("href", "/media");
    expect(screen.getByRole("link", { name: /project studio/i })).toHaveAttribute("href", "/studio");
    expect(screen.getByRole("link", { name: /render queue/i })).toHaveAttribute("href", "/queue");
    expect(screen.getByRole("link", { name: /ai analysis/i })).toHaveAttribute("href", "/analysis");
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend; npx vitest run components/WorkspaceShell.test.tsx`  
Expected: FAIL — modules not found.

- [ ] **Step 3: Implement provider + shell**

`WorkspaceProvider.tsx` — move state/effects from `src/App.tsx` into context:

- On mount: `getApiBaseUrl`, `getCapabilities`, `getProfiles`, `refreshAll` (dashboard/media/projects/renders).
- `handleCreateProjectWithAsset` creates project then `goStudio(created.id)`.
- `goStudio` / `goAnalysis` / `goQueue` use `useRouter().push` with query when ids provided (`/studio?project=…`, `/analysis?asset=…`).
- Sync `selectedProjectId` / `analysisAssetId` from `useSearchParams()` when present.

`WorkspaceShell.tsx` — port aside markup from `App.tsx`, replace `<button onClick={setTab}>` with:

```tsx
import Link from "next/link";
import { usePathname } from "next/navigation";

const href =
  item.id === "dashboard" ? "/" : `/${item.id}`;
const active = pathname === href || (href !== "/" && pathname.startsWith(href));

<Link href={href} className={...}>...</Link>
```

Keep backend error banner + Retry calling the same refresh helpers from context.

Mark both files `"use client"` at top.

Update `app/layout.tsx`:

```tsx
import type { Metadata } from "next";
import "./globals.css";
import { WorkspaceProvider } from "@/components/WorkspaceProvider";
import { WorkspaceShell } from "@/components/WorkspaceShell";

export const metadata: Metadata = {
  title: "ClipForge AI",
  description: "Local Clipping Studio",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <WorkspaceProvider>
          <WorkspaceShell>{children}</WorkspaceShell>
        </WorkspaceProvider>
      </body>
    </html>
  );
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend; npx vitest run components/WorkspaceShell.test.tsx`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/components/WorkspaceProvider.tsx frontend/components/WorkspaceShell.tsx frontend/components/WorkspaceShell.test.tsx frontend/app/layout.tsx
git commit -m "feat(frontend): add workspace shell with Next.js route navigation"
```

---

### Task 5: Wire App Router pages to ported screens

**Files:**
- Modify: `frontend/app/page.tsx`
- Create: `frontend/app/media/page.tsx`
- Create: `frontend/app/studio/page.tsx`
- Create: `frontend/app/queue/page.tsx`
- Create: `frontend/app/analysis/page.tsx`
- Create: `frontend/app/campaigns/page.tsx`
- Create: `frontend/app/analytics/page.tsx`
- Modify: `frontend/pages/DashboardPage.tsx` — change `onNavigate` to accept path keys or keep tab ids and map in the route page

**Interfaces:**
- Consumes: `useWorkspace()`, existing page component props
- Produces: each route renders the corresponding screen with live context data

- [ ] **Step 1: Implement route pages as Client Components**

Each file starts with `"use client"`.

`app/page.tsx`:

```tsx
"use client";

import { DashboardPage } from "@/pages/DashboardPage";
import { useWorkspace } from "@/components/WorkspaceProvider";
import { useRouter } from "next/navigation";

export default function HomePage() {
  const { dashboard, capabilities, loading } = useWorkspace();
  const router = useRouter();
  return (
    <DashboardPage
      summary={dashboard}
      capabilities={capabilities}
      loading={loading}
      onNavigate={(tab) => {
        const path = tab === "media" ? "/media" : tab === "studio" ? "/studio" : "/queue";
        router.push(path);
      }}
    />
  );
}
```

`app/media/page.tsx`: wire `MediaLibraryPage` with `media`, `apiBaseUrl`, `refreshAll`, `handleCreateProjectWithAsset`, and `onFindClips` → `goAnalysis(asset.id)`.

`app/studio/page.tsx`: wire `StudioPage`; `onSelectProject` updates context + `router.push(/studio?project=id)`; `onNavigateQueue` → `goQueue()`.

`app/queue/page.tsx`: wire `RenderQueuePage`.

`app/analysis/page.tsx`: wire `AnalysisPage` with `initialAssetId` from context / `?asset=`; `onAccepted` → `goStudio(projectId)` + `refreshAll`.

`app/campaigns/page.tsx` / `app/analytics/page.tsx`: render `UpcomingPhasePage` with the same title/phase/description/capabilities strings currently in `App.tsx`.

- [ ] **Step 2: Replace dashboard smoke test with shell+route coverage**

Create `frontend/app/home.smoke.test.tsx` (or update a top-level `App.test.tsx`):

```tsx
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import HomePage from "@/app/page";
import { WorkspaceProvider } from "@/components/WorkspaceProvider";
import { WorkspaceShell } from "@/components/WorkspaceShell";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

// Reuse the same fetch stub pattern from former App.test.tsx (capabilities, profiles, dashboard, empty lists)
```

Assert `Studio Dashboard` and `NVENC Ready` still appear when capabilities recommend `h264_nvenc`. Keep util tests from old `App.test.tsx` in `lib/utils.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { formatBytes, formatDuration, validateTrimRange } from "@/lib/utils";

describe("Utility validators & formatters", () => {
  it("formats bytes and durations accurately", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(1024 * 1024)).toBe("1.0 MB");
    expect(formatDuration(65.4)).toBe("01:05.4");
    expect(formatDuration(null)).toBe("--:--");
  });

  it("validates clip trim bounds safely", () => {
    expect(validateTrimRange(1, 5, 10)).toBeNull();
    expect(validateTrimRange(-1, 5, 10)).toMatch(/negative/i);
    expect(validateTrimRange(5, 5, 10)).toMatch(/greater than/i);
    expect(validateTrimRange(1, 20, 10)).toMatch(/exceeds/i);
  });
});
```

- [ ] **Step 3: Run frontend tests**

Run: `cd frontend; npm test`  
Expected: all Vitest suites PASS.

- [ ] **Step 4: Commit**

```bash
git add frontend/app frontend/lib/utils.test.ts frontend/pages/DashboardPage.tsx
git commit -m "feat(frontend): wire App Router pages to ClipForge screens"
```

---

### Task 6: CORS defaults for Next origin

**Files:**
- Modify: `backend/app/core/config.py` (`cors_origins` default)
- Create: `backend/tests/test_cors_defaults.py`

**Interfaces:**
- Consumes: `Settings.cors_origins` / `cors_origin_list`
- Produces: default list includes `http://localhost:3000` and `http://127.0.0.1:3000` (keep existing 5173/4173/8765/`null` entries for compatibility until desktop is updated)

- [ ] **Step 1: Write the failing test**

```python
from app.core.config import Settings

def test_default_cors_includes_next_dev_origins():
    origins = Settings().cors_origin_list
    assert "http://localhost:3000" in origins
    assert "http://127.0.0.1:3000" in origins
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_cors_defaults.py -v`  
Expected: FAIL assertion for `:3000`.

- [ ] **Step 3: Update default CORS string**

In `backend/app/core/config.py`, extend the default to:

```python
cors_origins: str = Field(
    default=(
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173,"
        "http://localhost:8765,http://127.0.0.1:8765,null"
    )
)
```

No API route changes.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_cors_defaults.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/core/config.py backend/tests/test_cors_defaults.py
git commit -m "fix(backend): allow Next.js dev origins in CORS defaults"
```

---

### Task 7: Scripts, README, e2e ports, desktop stale note

**Files:**
- Modify: `scripts/dev.ps1`
- Modify: `README.md`
- Modify: `e2e/playwright.config.ts`
- Modify: `e2e/tests/phase1.spec.ts` (`UI_PORT`)
- Create or Modify: `desktop/README.md` (short stale note)

**Interfaces:**
- Consumes: Next `npm run dev` on 3000
- Produces: `-WebOnly` launches backend + Next; docs say browser-first on 3000; Electron marked stale for this slice

- [ ] **Step 1: Update `scripts/dev.ps1`**

Change the `-WebOnly` branch messaging and keep `npm run dev` (now Next):

```powershell
if ($WebOnly) {
    Write-Host "Starting FastAPI backend (http://127.0.0.1:8765) and Next.js UI (http://127.0.0.1:3000)..." -ForegroundColor Cyan
    ...
}
else {
    Write-Host "NOTE: Electron desktop packaging still expects the old Vite build output and is stale this slice." -ForegroundColor Yellow
    Write-Host "Prefer .\scripts\dev.ps1 -WebOnly for the Next.js web UI." -ForegroundColor Yellow
    ...
}
```

- [ ] **Step 2: Update README Quick Start wording**

In `README.md`, change stack line to mention Next.js App Router (web-first); document:

```powershell
.\scripts\dev.ps1 -WebOnly
# UI: http://127.0.0.1:3000  API: http://127.0.0.1:8765
```

Note Electron path is temporarily stale.

- [ ] **Step 3: Point Playwright at 3000**

`e2e/playwright.config.ts`: `baseURL: "http://127.0.0.1:3000"`  
`e2e/tests/phase1.spec.ts`: `const UI_PORT = 3000;`

- [ ] **Step 4: Desktop stale note**

Create `desktop/README.md`:

```md
# ClipForge desktop (Electron)

This package still assumes a Vite-built frontend artifact and is **not updated** in the Next.js frontend shell slice.

Use the web UI instead:

```powershell
.\scripts\dev.ps1 -WebOnly
```

Electron + Next packaging is a later slice.
```

- [ ] **Step 5: Commit**

```bash
git add scripts/dev.ps1 README.md e2e/playwright.config.ts e2e/tests/phase1.spec.ts desktop/README.md
git commit -m "docs: point web workflows at Next.js port 3000"
```

---

### Task 8: Remove Vite SPA leftovers and verify green

**Files:**
- Delete: `frontend/vite.config.ts`, `frontend/index.html`, `frontend/src/**` (entire tree once nothing imports it)
- Modify: `frontend/package.json` if any Vite app dep remains
- Verify: tests + build + typecheck

**Interfaces:**
- Consumes: completed Next tree
- Produces: no Vite entrypoints; CI-equivalent frontend commands green

- [ ] **Step 1: Delete Vite-only files**

Remove:

- `frontend/vite.config.ts`
- `frontend/index.html`
- `frontend/src/` (entire directory, including old `App.tsx`, `main.tsx`, `vite-env.d.ts`)

Confirm no remaining imports of `import.meta.env` or `@/App`.

- [ ] **Step 2: Full frontend verification**

```powershell
cd frontend
npm test
npm run typecheck
npm run build
```

Expected: tests PASS; `tsc --noEmit` clean; `next build` succeeds without backend.

- [ ] **Step 3: Backend CORS test still green**

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_cors_defaults.py -q
```

Expected: PASS.

- [ ] **Step 4: Manual smoke checklist (record in commit message body or leave unchecked notes)**

With backend running and `npm run dev`:

1. Open `/` — dashboard loads or shows retryable backend banner if API down.
2. Open `/media`, `/studio`, `/queue`, `/analysis`, `/campaigns`, `/analytics` — chrome + page render.
3. With API up: media list / Find clips navigation to `/analysis?asset=…` works.
4. Stop backend — banner appears; Retry recovers after restart.

- [ ] **Step 5: Commit**

```bash
git add -A frontend
git commit -m "chore(frontend): remove Vite SPA entrypoints after Next cutover"
```

---

## Self-review checklist (author)

1. **Spec coverage:** Routes table → Task 5; API env + default → Task 1; CORS → Task 6; Tailwind/Next shell → Task 2–3; tests → Tasks 1, 3–5, 8; scripts/README/desktop stale → Task 7; no Gemini/Remotion/Electron packaging → respected.
2. **Placeholders:** None intentional; smoke steps are concrete checklist items.
3. **Types:** `useWorkspace` / nav hrefs / `getApiBaseUrl` names consistent across tasks.

## Execution handoff

Plan complete and saved to `docs/superpowers/plans/2026-12-14-nextjs-frontend-shell.md`. Two execution options:

**1. Subagent-Driven (recommended)** — fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** — execute tasks in this session using executing-plans, batch execution with checkpoints

Which approach?
