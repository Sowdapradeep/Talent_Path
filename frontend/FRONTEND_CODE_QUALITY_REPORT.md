# TalentPath website: code quality report

Date: 21 Dec 2026 · Scope: `frontend/` only (React 19, Vite 6, TypeScript strict) · Status: local changes, not yet committed or deployed

This pass improved the website's code without changing what users see or do. No backend API, database schema, AI agent, route, test ID or response format was changed. Problems that need a backend or infrastructure change are listed in section 5 and were not implemented.

## 1. Before and after

All numbers were measured on this codebase. "Before" is the state at commit `b299d1e` plus the uncommitted feature work that preceded this pass. There was no ESLint configuration before, so the "before" lint counts use the configuration added in this pass.

| Metric | Before | After |
|---|---|---|
| TypeScript errors (strict mode) | 0 | 0 |
| ESLint errors | 203 | 0 |
| ESLint warnings | 33 | 31 (all fast-refresh hints, see 4.4) |
| Explicit `any` types | 181 | 1 (React `lazy()` signature, see 4.1) |
| React hook rule findings | 23 | 0 |
| Unit tests | none | 20 tests in 4 files (Vitest) |
| Browser tests (Playwright) | 44 | 44, see section 3 |
| First JavaScript download | 788.7 kB, over Vite's 500 kB warning | 399.2 kB (127.0 kB gzipped); charts (399.4 kB) load with the dashboard |
| Largest source file | `StudioPage.tsx`, 987 lines | `PeoplePage.tsx`, 638 lines (`StudioPage.tsx` is now 351) |
| Source files / lines | 63 / 9,611 | 80 / 10,411 |
| CI checks on the website | build | lint, unit tests, build |
| `npm audit`, production dependencies | not measured | 0 vulnerabilities |
| `dangerouslySetInnerHTML` uses | 0 | 0 |
| Real `console.log` calls | 0 (2 matches, both inside strings) | 0 (unchanged) |
| Lines over 160 characters | 427 | 430 (formatting deferred, see 4.5) |

## 2. What changed

### 2.1 Types for every API response
- New folder `src/types/`, one file per domain: `catalog`, `studio`, `assessment` (with the viva), `learning`, `people`, `profile`, `monitoring` and `security`.
- Each type was written from the backend code that builds the response, not guessed from the screens. Every file names its source module.
- `api<T>()` now defaults to `unknown` instead of `any`. A response used without a type no longer compiles.
- Strict types exposed values that can be missing, for example a topic with no next topic or a diagnostic without progress. Each one is now handled with an explicit check rather than a type cast. Section 2.5 covers the cases that were real bugs.

### 2.2 React hooks
The current React hooks lint rules (eslint-plugin-react-hooks 7) found 23 issues. All are fixed without switching any rule off.

- **State reset when a value changes:** 14 places reset state inside an effect, which renders the screen twice. Examples are a new topic in the Studio, a new route in the menu, a new tab in Queries and reopening the search box. They now adjust the state during render, as React recommends.
- **Data loading:** the session check, the `useApi` hook and the People and Queries loaders update state only when the response arrives.
- **Impure render code:** two components read `Date.now()` during render. They now fix the time once per view.
- **Other:** one ref was updated during render, and one memo had a dependency that changed on every render. Both are fixed.
- **`useApi`:** extra reload triggers (`deps`) are passed to the effect directly, so no lint rule needs to be disabled.
- **Disable comments kept on purpose:** three effects in the Studio keep their `exhaustive-deps` disable comments. Each one must run only when its trigger changes. For example, a code draft must never be saved under the next exercise's key.

### 2.3 Structure
- The Studio page is split into one file per panel: `TutorPanel.tsx` (with speech input and the notes download), `LearningPanel.tsx`, `CodePanel.tsx` and `PanelCard.tsx`. The code was moved, not rewritten.
- The speech-recognition lookup, previously copied in the Studio and the viva, is now `lib/speech.ts`.
- The roadmap types, previously local to `RoadmapPage`, are shared from `types/learning.ts`.

### 2.4 Performance
The dashboard, the only eagerly loaded screen with charts, is now loaded on demand. This took the charts library out of the first download, so the first download was halved. The large-chunk warning was removed by splitting the code, not by raising the threshold.

### 2.5 Bugs found and fixed
1. **Diagnostic coding questions would stop the page.**
   - Problem: the page passed `item.spec` to the problem layout, but the server does not send `spec` for diagnostic items. A backend test confirms it is not in the response.
   - Why tests missed it: the browser suite passed only because its diagnostic never reaches a coding question.
   - Fix: the page now builds the layout from the fields that are sent. Parts a diagnostic question does not have are hidden: difficulty, example explanations, edge cases and follow-up. Assessment questions always have every part, so their display is unchanged. The full fix is on the server (section 5).
2. **Two-factor setup:**
   - Problem: the page stored any reply as "setup data".
   - Fix: it now stores only a reply that contains recovery codes.
3. **Profile fields longer than the database allows:**
   - Problem: career goal, location, department and skill cluster accepted longer text than their database columns hold.
   - Fix: the website now limits them to the column sizes and says so while typing.
4. **Unstable browser test (`websocket-reconnect`):**
   - Problem: in a full run, other tests sent real notices to the same demo student, so the expected unread count was wrong.
   - Fix: the test now counts its own two notices by name in the open notification list, so it no longer depends on other tests. It still fails if a replayed notice is counted twice. A `data-testid="notification-list"` was added; no existing test ID changed.

## 3. Verification

| Check | Command | Result |
|---|---|---|
| Types | `npm run typecheck` | 0 errors |
| Lint | `npm run lint` | 0 errors, 31 warnings |
| Unit tests | `npm test` | 20 passed (the date tests also pass under a US time zone) |
| Build | `npm run build` | passes, no chunk warning |
| Browser tests | `npm run test:e2e` | 44 passed (full run, 10 min) |
| Backend tests | `pytest` (backend unchanged by this pass) | 331 passed |

## 4. Decisions and exceptions

### 4.1 One `any` left
`lazyPage()` in `main.tsx` uses the same constraint as React's own `lazy<T extends ComponentType<any>>`. Every narrower type is rejected by `lazy()` itself. The single disable comment explains why.

### 4.2 Error handling
- Every route renders inside an error boundary, so one broken screen does not blank the app.
- Loading errors show a message with a retry button.
- `api()` never retries a request automatically, so a non-idempotent request (submit, invite, delete) is never sent twice.

### 4.3 Security checks in the browser code
- No HTML is injected (`dangerouslySetInnerHTML` is not used).
- No password, one-time code or recovery code is written to the console or sent to analytics.
- Recovery codes are shown once and downloaded only when the user asks.

### 4.4 Fast-refresh warnings (31)
These warnings only affect hot reload during development: a file that exports both components and helpers (for example `useAuth` next to `AuthProvider`) reloads the page instead of patching it in place. They do not affect the built website. Splitting 11 files only to silence a development hint was judged not worth the churn.

### 4.5 Formatting
- Prettier is configured: `.prettierrc.json`, plus `npm run format` and `npm run format:check`.
- The code has not been reformatted yet, because Prettier would rewrite 69 of the 72 files that existed before this pass.
- Recommendation: run `npm run format` as its own format-only commit, then add `format:check` to CI.

### 4.6 New development tools
These are development dependencies only; nothing new is shipped to users:
- ESLint 10 with typescript-eslint, eslint-plugin-react-hooks and eslint-plugin-react-refresh;
- Prettier;
- Vitest 5. Vitest 3 was tried first, but it brought dependencies with security advisories. Vitest 5 has none.

## 5. Recommendations outside the website (not implemented)

| Area | Finding | Recommended change |
|---|---|---|
| Backend: diagnostic | Diagnostic coding questions are sent without `spec`, so the page cannot show difficulty, example explanations, edge cases or follow-up | Add `"spec"` to the coding fields in `assessment.public_item`; `coding_item` already builds it |
| Backend: profile limits | The server accepts a 300-character career goal for a 200-character column. Location, skill cluster and department accept 200 characters for 100-character columns. On PostgreSQL, a long value fails with a server error instead of a clear message | Match `validation.place(...)` limits to the column sizes |
| Infrastructure: headers | The website is served without a Content-Security-Policy or other security headers | Add `headers` to `frontend/vercel.json` (CSP, `X-Content-Type-Options`, `Referrer-Policy`, `frame-ancestors`) and test against the live site |
| Backend: session token | The sign-in token is kept in `localStorage`, which any injected script could read | Consider an `HttpOnly`, `Secure`, `SameSite` cookie set by the server |

## 6. Not done in this pass
- **Accessibility:** no automated audit (for example axe) or screen-reader test was run. Existing labels and test IDs were kept.
- **Code coverage:** coverage is not measured; no coverage tool was added.
- **Large files:** `PeoplePage.tsx` (638 lines), `Layout.tsx` (478) and `PersonPage.tsx` (469) could be split by section, as the Studio was.
