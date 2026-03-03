export type StrategyState =
  | "IDLE"
  | "WAIT_COMPRESSION"
  | "WAIT_BREAKOUT"
  | "WAIT_RETEST"
  | "ENTER_PENDING"
  | "IN_POSITION"
  | "EXIT_PENDING"
  | "COOLDOWN"
  | "HALT_DAILY";

export type MarketMode = "TREND_MODE" | "RANGE_MODE" | "NO_TRADE";

export interface BotStatus {
  market: string;
  state: StrategyState;
  mode: MarketMode;
  equityKrw: number;
  dailyRealizedR: number;
  consecutiveLosses: number;
  cooldownUntil?: string;
  lastUpdated: string;
}

export interface PositionRow {
  id: string;
  openedAt: string;
  entryPrice: number;
  stopPrice: number;
  tp1Price: number;
  tp2Price: number;
  qtyOpen: number;
  pnlR: number;
}

export interface EventLog {
  id: string;
  ts: string;
  state: StrategyState;
  message: string;
}

export interface CandleBar {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface StrategyLevels {
  boxHigh?: number;
  boxLow?: number;
  breakoutLevel?: number;
  entryPrice?: number;
  stopPrice?: number;
  tp1Price?: number;
  tp2Price?: number;
}

export interface RiskSettings {
  riskPerTrade: number;
  dailyMaxLossR: number;
  maxConsecLosses: number;
  cooldownMinutes: number;
}

export interface ClosedTrade {
  id: string;
  openedAt: string;
  closedAt: string;
  entryPrice: number;
  exitPrice: number;
  qty: number;
  pnlKrw: number;
  pnlR: number;
  reason: string;
}

export interface EquityPoint {
  ts: string;
  equityKrw: number;
}

export interface PerformanceSummary {
  initialEquityKrw: number;
  currentEquityKrw: number;
  netPnlKrw: number;
  netReturnPct: number;
  totalTrades: number;
  wins: number;
  losses: number;
  winRatePct: number;
  avgTradeR: number;
  maxDrawdownPct: number;
}
