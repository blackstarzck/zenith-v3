# React Optimization Guidelines (Zenith Frontend)

This document is mandatory for all React UI work in `frontend/`.

## 1) Rendering Rules

1. Keep state local to the smallest component that needs it.
2. Avoid storing derived values in state; compute with `useMemo`.
3. Use `React.memo` for presentational components that receive stable props.
4. Keep prop identity stable with `useCallback` and memoized config objects.
5. Use stable keys from backend IDs, never array indices for dynamic lists.

## 2) Data Fetching and Polling

1. Poll server resources with one reusable hook and one interval per resource.
2. Prevent redundant re-renders: update state only when data actually changed.
3. Split independent resources (`status`, `positions`, `events`) to avoid full-page updates.
4. Abort in-flight requests on unmount to prevent race conditions.

## 3) Expensive UI Work

1. Defer non-urgent filtering/search using `useDeferredValue`.
2. Memoize Antd table column definitions and heavy row mapping.
3. Use pagination/virtualization for large tables and logs.
4. Lazy-load non-critical panels with `React.lazy` + `Suspense`.

## 4) Component Architecture

1. Separate concerns:
   - `services`: API clients
   - `hooks`: polling/cache/update logic
   - `components`: pure UI
   - `pages`: composition layer
2. Components must be deterministic:
   - no hidden side effects during render
   - no mutable module-level UI state

## 5) UX and Performance Budget

1. Dashboard refresh target: no visible jank at 3s polling.
2. Initial route should render meaningful content within one paint.
3. Keep bundle lean:
   - code split heavy panels
   - avoid adding charting libraries unless required

## 6) Review Checklist

1. Does every `useEffect` have a clear dependency reason?
2. Are callbacks/objects passed to memoized children stable?
3. Are list/table columns memoized?
4. Are filters/search operations deferred or memoized?
5. Is unnecessary global state avoided?
