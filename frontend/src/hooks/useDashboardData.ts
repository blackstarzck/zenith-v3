import { useCallback, useMemo } from "react";

import {
  fetchCandles,
  fetchClosedTrades,
  fetchEquityCurve,
  fetchEvents,
  fetchLevels,
  fetchPerformanceSummary,
  fetchPositions,
  fetchRiskSettings,
  fetchStatus,
  updateRiskSettings
} from "../services/api";
import type {
  BotStatus,
  CandleBar,
  ClosedTrade,
  EquityPoint,
  EventLog,
  PerformanceSummary,
  PositionRow,
  RiskSettings,
  StrategyLevels
} from "../types/dashboard";
import { usePollingResource } from "./usePollingResource";

const POLL_FAST_MS = 3000;
const CANDLE_POLL_MS = 2000;
const POLL_NORMAL_MS = 5000;

function sameStatus(prev: BotStatus | null, next: BotStatus): boolean {
  if (!prev) return false;
  return (
    prev.state === next.state &&
    prev.mode === next.mode &&
    prev.equityKrw === next.equityKrw &&
    prev.dailyRealizedR === next.dailyRealizedR &&
    prev.consecutiveLosses === next.consecutiveLosses
  );
}

function samePositions(prev: PositionRow[] | null, next: PositionRow[]): boolean {
  if (!prev) return false;
  if (prev.length !== next.length) return false;
  for (let i = 0; i < prev.length; i += 1) {
    const p = prev[i];
    const n = next[i];
    if (
      p.id !== n.id ||
      p.openedAt !== n.openedAt ||
      p.entryPrice !== n.entryPrice ||
      p.stopPrice !== n.stopPrice ||
      p.tp1Price !== n.tp1Price ||
      p.tp2Price !== n.tp2Price ||
      p.qtyOpen !== n.qtyOpen ||
      p.pnlR !== n.pnlR
    ) {
      return false;
    }
  }
  return true;
}

function sameEvents(prev: EventLog[] | null, next: EventLog[]): boolean {
  if (!prev) return false;
  if (prev.length !== next.length) return false;
  if (prev.length === 0) return true;
  const prevFirst = prev[0];
  const prevLast = prev[prev.length - 1];
  const nextFirst = next[0];
  const nextLast = next[next.length - 1];
  return (
    prevFirst.id === nextFirst.id &&
    prevFirst.ts === nextFirst.ts &&
    prevLast.id === nextLast.id &&
    prevLast.ts === nextLast.ts
  );
}

function sameCandles(prev: CandleBar[] | null, next: CandleBar[]): boolean {
  if (!prev) return false;
  if (prev.length !== next.length) return false;
  if (prev.length === 0) return true;
  const a = prev[prev.length - 1];
  const b = next[next.length - 1];
  return a.time === b.time && a.open === b.open && a.high === b.high && a.low === b.low && a.close === b.close;
}

function sameObjectByJson<T extends object>(prev: T | null, next: T): boolean {
  if (!prev) return false;
  const keys = Object.keys(next) as Array<keyof T>;
  for (const key of keys) {
    if (prev[key] !== next[key]) return false;
  }
  return true;
}

function sameClosedTrades(prev: ClosedTrade[] | null, next: ClosedTrade[]): boolean {
  if (!prev) return false;
  if (prev.length !== next.length) return false;
  if (prev.length === 0) return true;
  const p0 = prev[0];
  const n0 = next[0];
  return (
    p0.id === n0.id &&
    p0.closedAt === n0.closedAt &&
    p0.pnlKrw === n0.pnlKrw &&
    p0.pnlR === n0.pnlR &&
    prev[prev.length - 1]?.id === next[next.length - 1]?.id
  );
}

function sameEquityCurve(prev: EquityPoint[] | null, next: EquityPoint[]): boolean {
  if (!prev) return false;
  if (prev.length !== next.length) return false;
  if (prev.length === 0) return true;
  const a = prev[prev.length - 1];
  const b = next[next.length - 1];
  return a.ts === b.ts && a.equityKrw === b.equityKrw;
}

function samePerformanceSummary(prev: PerformanceSummary | null, next: PerformanceSummary): boolean {
  if (!prev) return false;
  return (
    prev.currentEquityKrw === next.currentEquityKrw &&
    prev.netPnlKrw === next.netPnlKrw &&
    prev.netReturnPct === next.netReturnPct &&
    prev.totalTrades === next.totalTrades &&
    prev.winRatePct === next.winRatePct &&
    prev.maxDrawdownPct === next.maxDrawdownPct
  );
}

export interface DashboardData {
  status: BotStatus | null;
  positions: PositionRow[];
  events: EventLog[];
  candles: CandleBar[];
  levels: StrategyLevels | null;
  performance: PerformanceSummary | null;
  closedTrades: ClosedTrade[];
  equityCurve: EquityPoint[];
  settings: RiskSettings | null;
  loading: boolean;
  errors: string[];
  saveSettings: (next: RiskSettings) => Promise<void>;
  refreshAll: () => Promise<void>;
}

export function useDashboardData(): DashboardData {
  const status = usePollingResource(fetchStatus, POLL_FAST_MS, sameStatus);
  const positions = usePollingResource(fetchPositions, POLL_FAST_MS, samePositions);
  const events = usePollingResource(fetchEvents, POLL_NORMAL_MS, sameEvents);
  const candles = usePollingResource(fetchCandles, CANDLE_POLL_MS, sameCandles);
  const levels = usePollingResource(fetchLevels, POLL_FAST_MS, sameObjectByJson);
  const performance = usePollingResource(fetchPerformanceSummary, POLL_FAST_MS, samePerformanceSummary);
  const closedTrades = usePollingResource(fetchClosedTrades, POLL_FAST_MS, sameClosedTrades);
  const equityCurve = usePollingResource(fetchEquityCurve, POLL_FAST_MS, sameEquityCurve);
  const settings = usePollingResource(fetchRiskSettings, POLL_NORMAL_MS, sameObjectByJson);

  const saveSettings = useCallback(
    async (next: RiskSettings) => {
      await updateRiskSettings(next);
      await settings.refresh();
    },
    [settings]
  );

  const refreshAll = useCallback(async () => {
    await Promise.all([
      status.refresh(),
      positions.refresh(),
      events.refresh(),
      candles.refresh(),
      levels.refresh(),
      performance.refresh(),
      closedTrades.refresh(),
      equityCurve.refresh(),
      settings.refresh()
    ]);
  }, [candles, closedTrades, equityCurve, events, levels, performance, positions, settings, status]);

  const errors = useMemo(() => {
    return [
      status.error,
      positions.error,
      events.error,
      candles.error,
      levels.error,
      performance.error,
      closedTrades.error,
      equityCurve.error,
      settings.error
    ].filter((v): v is string => Boolean(v));
  }, [
    candles.error,
    closedTrades.error,
    equityCurve.error,
    events.error,
    levels.error,
    performance.error,
    positions.error,
    settings.error,
    status.error
  ]);

  return {
    status: status.data,
    positions: positions.data ?? [],
    events: events.data ?? [],
    candles: candles.data ?? [],
    levels: levels.data,
    performance: performance.data,
    closedTrades: closedTrades.data ?? [],
    equityCurve: equityCurve.data ?? [],
    settings: settings.data,
    loading:
      status.loading ||
      positions.loading ||
      events.loading ||
      candles.loading ||
      levels.loading ||
      performance.loading ||
      closedTrades.loading ||
      equityCurve.loading ||
      settings.loading,
    errors,
    saveSettings,
    refreshAll
  };
}
