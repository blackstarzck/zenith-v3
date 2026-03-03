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
import {
  getMockCandles,
  getMockClosedTrades,
  getMockEquityCurve,
  getMockEvents,
  getMockLevels,
  getMockPerformanceSummary,
  getMockPositions,
  getMockRiskSettings,
  getMockStatus,
  patchMockRiskSettings
} from "../mocks/mockApi";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";
const USE_MOCK = (import.meta.env.VITE_USE_MOCK ?? "false").toLowerCase() === "true";
const USE_UPBIT_CANDLE = (import.meta.env.VITE_USE_UPBIT_CANDLE ?? "true").toLowerCase() === "true";
const UPBIT_MARKET = import.meta.env.VITE_UPBIT_MARKET ?? "KRW-XRP";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json"
    },
    ...init
  });
  if (!response.ok) {
    throw new Error(`Request failed (${response.status}) for ${path}`);
  }
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.toLowerCase().includes("application/json")) {
    const text = await response.text();
    const hint = text.trim().slice(0, 32).replace(/\s+/g, " ");
    throw new Error(`Non-JSON response for ${path}. Check VITE_API_BASE_URL. got="${hint}"`);
  }
  return (await response.json()) as T;
}

async function fetchUpbitCandles(signal?: AbortSignal): Promise<CandleBar[]> {
  const response = await fetch(
    `https://api.upbit.com/v1/candles/minutes/1?market=${encodeURIComponent(UPBIT_MARKET)}&count=300`,
    { signal }
  );
  if (!response.ok) {
    throw new Error(`Upbit candles failed (${response.status})`);
  }
  const rows = (await response.json()) as Array<{
    candle_date_time_utc: string;
    opening_price: number;
    high_price: number;
    low_price: number;
    trade_price: number;
  }>;
  return rows
    .slice()
    .reverse()
    .map((row) => ({
      time: Math.floor(new Date(`${row.candle_date_time_utc}Z`).getTime() / 1000),
      open: Number(row.opening_price),
      high: Number(row.high_price),
      low: Number(row.low_price),
      close: Number(row.trade_price)
    }));
}

export async function fetchStatus(signal?: AbortSignal): Promise<BotStatus> {
  if (USE_MOCK) return getMockStatus();
  return request<BotStatus>("/api/bot/status", { signal });
}

export async function fetchPositions(signal?: AbortSignal): Promise<PositionRow[]> {
  if (USE_MOCK) return getMockPositions();
  return request<PositionRow[]>("/api/bot/positions", { signal });
}

export async function fetchEvents(signal?: AbortSignal): Promise<EventLog[]> {
  if (USE_MOCK) return getMockEvents();
  return request<EventLog[]>("/api/bot/events?limit=200", { signal });
}

export async function fetchCandles(signal?: AbortSignal): Promise<CandleBar[]> {
  if (USE_UPBIT_CANDLE) {
    try {
      return await fetchUpbitCandles(signal);
    } catch (error) {
      if (!USE_MOCK) throw error;
    }
  }
  if (USE_MOCK) return getMockCandles();
  return request<CandleBar[]>("/api/bot/candles?tf=1m&count=300", { signal });
}

export async function fetchLevels(signal?: AbortSignal): Promise<StrategyLevels> {
  if (USE_MOCK) return getMockLevels();
  return request<StrategyLevels>("/api/bot/levels", { signal });
}

export async function fetchRiskSettings(signal?: AbortSignal): Promise<RiskSettings> {
  if (USE_MOCK) return getMockRiskSettings();
  return request<RiskSettings>("/api/bot/settings", { signal });
}

export async function updateRiskSettings(payload: RiskSettings): Promise<RiskSettings> {
  if (USE_MOCK) return patchMockRiskSettings(payload);
  return request<RiskSettings>("/api/bot/settings", {
    method: "PATCH",
    body: JSON.stringify(payload)
  });
}

export async function fetchPerformanceSummary(signal?: AbortSignal): Promise<PerformanceSummary> {
  if (USE_MOCK) return getMockPerformanceSummary();
  return request<PerformanceSummary>("/api/bot/performance/summary", { signal });
}

export async function fetchClosedTrades(signal?: AbortSignal): Promise<ClosedTrade[]> {
  if (USE_MOCK) return getMockClosedTrades();
  return request<ClosedTrade[]>("/api/bot/performance/trades?limit=100", { signal });
}

export async function fetchEquityCurve(signal?: AbortSignal): Promise<EquityPoint[]> {
  if (USE_MOCK) return getMockEquityCurve();
  return request<EquityPoint[]>("/api/bot/performance/equity-curve?count=300", { signal });
}
