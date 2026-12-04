---
name: frontend
description: Front-end rules for the agentic factory (React, TypeScript, Vite, shadcn/ui, Motion, Vitest and Testing Library). Use when writing, testing or reviewing a ticket that touches front-end files (.ts, .tsx, .css), or when planning a feature with a web interface.
---

# Front end

How a front-end ticket is built and judged in the factory. The factory standards and the feature spec come first; this skill adds what is specific to the browser.

## Stack

- React with TypeScript `strict`, built by Vite into static files served by the project's own service, on the same origin as its API: no CORS, no server rendering.
- shadcn/ui components copied into the repository (Radix UI + Tailwind). A component taken from elsewhere is reviewed as our own code.
- For a content "moment" (device mockup, social card, rich card), copy a component from opensourceui.in (MIT, React + Tailwind v4, https://github.com/bidyut10/opensourceui). It is not a shadcn registry and has no dark mode: keep shadcn/ui for controls (buttons, forms, dialogs, menus), whose Radix primitives handle keyboard, focus and ARIA.
- Motion for animation. Vitest and Testing Library for tests. No state library until a real need is shown: React state and one data-fetching hook first.
- Every new dependency is pinned in the lockfile and named in the feature architecture (F-009).

## Tests

- Test through the seam named by the architecture, usually the whole app rendered with a fake HTTP client and fake adapters (identity, time). Never assert on component state, hooks or class names.
- Query as a user does: `getByRole`, `getByLabelText`, `getByText`. Act with `userEvent`, not `fireEvent`. A test that needs `getByTestId` points to an accessibility gap: fix the markup first.
- Fake time (`vi.useFakeTimers`) for polling and debouncing; set `document.visibilityState` and `matchMedia` (`prefers-reduced-motion`) explicitly.
- A red test fails on an assertion (F-015): `expect(...)` failing, never a thrown setup error or a missing module. Create the skeleton component first so the import works.
- The guard runs Vitest when a `package.json` declares it, and reads its JSON report. A red test must fail on an `expect` (AssertionError), on `Error: not implemented` from a skeleton, or on a Testing Library query that finds nothing. A new test green at once carries its reason in the test metadata: `it("…", ({ task }) => { task.meta.factory_green_ok = "reason"; … })`.
- A TypeScript skeleton holds only imports, types, one-line function signatures whose body is `throw new Error("not implemented")`, and empty error classes. Keep test titles literal strings: a dynamic title is always seen as a new test.
- Prove the path the test names (F-016): remove the guard, the `aria-*` attribute or the request it checks, see red, restore.

## Security

- Text from the server is rendered by JSX escaping only. `dangerouslySetInnerHTML`, `innerHTML`, `eval` and `new Function` are banned (ESLint rule that fails `make check`).
- No secret, token or session identifier in `localStorage`, `sessionStorage`, IndexedDB or a cookie readable by JavaScript. The session lives in an `HttpOnly` cookie set by the server.
- Requests go to the same origin with `credentials: "same-origin"`. A 401 from the API sends the user back to sign-in; never retry it silently.
- The built app runs under a strict CSP: no inline script or style attribute that needs `unsafe-inline`, no external script outside the domains the CSP lists.
- The interface guides, the server decides: hiding a button is comfort, not access control. Every refusal still comes from the API.

## Accessibility (WCAG 2.1 AA)

- Every action works with the keyboard, with a visible focus. A dialog or drawer traps focus while open and returns it to its trigger on close; Escape closes it.
- Icon buttons have an accessible name. Form fields have a label; errors use `aria-invalid`, `aria-describedby` and a summary with `role="alert"`.
- A change the user did not trigger (a card that moves, an agent that finishes) is announced by a polite `aria-live` region.
- Text contrast at least 4.5:1 (3:1 for large text and UI parts) on the dark theme.

## Motion and performance

- Animate only `transform` and `opacity`, so animations hold 60 frames per second. Under `prefers-reduced-motion: reduce`, no animation or transition plays (`MotionConfig reducedMotion="user"`).
- Budgets: main bundle under 200 KB gzipped, cumulative layout shift under 0.1. The build reports bundle size; a ticket that crosses the budget says why.
- Memoise (`memo`, `useMemo`, `useCallback`) only after a measured re-render problem. Polling replaces data without remounting the list: stable `key` from the server id, never the index.

## Visual fidelity

`design.md` names the visual reference (a mockup or a capture) and the reference sizes: desktop 1440 × 900 and phone 390 px. Tests in jsdom never render a pixel: they cannot see a layout, a cascade or a hidden element.

- A ticket that changes what the user sees is done only when its screens, captured in a real browser at the reference sizes, match the reference. The developer captures and reads the images at the code step, and names them in the report. The reviewer compares the same captures with the reference, side by side; a visible gap is a `[spec]` finding.
- Capture every screen the ticket touches (board, drawer, form, sign-in, error state), not only the first page.
- Common traps a capture shows at once: CSS outside a cascade layer beats Tailwind utilities; a flex child without a width collapses to 0 px; a fixed drawer under a sticky header hides its own title; a display rule with a bare class (`.who`) hides the same class elsewhere.
- Design choices come from `design.md`; for a new look, plan it first with the `frontend-design` skill.

## Review checklist

1. Tests go through the seam, query by role or label, and fail on an assertion when the code is removed.
2. No banned API (security list above), no secret in browser storage, no request to another origin.
3. Keyboard, focus, names, `aria-live` and reduced motion are handled for every new interaction.
4. New dependencies are pinned and listed in the architecture; the bundle budget holds.
5. Each screen the ticket touches, captured at the reference sizes, matches the visual reference of `design.md`.
