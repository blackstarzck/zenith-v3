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

let mockNow = Date.now();
const initialEquityKrw = 500000;
let tickCounter = 0;

const status: BotStatus = {
  market: "KRW-XRP",
  state: "IDLE",
  mode: "TREND_MODE",
  equityKrw: initialEquityKrw,
  dailyRealizedR: 0,
  consecutiveLosses: 0,
  lastUpdated: new Date(mockNow).toISOString()
};

const levels: StrategyLevels = {
  boxHigh: 875.4,
  boxLow: 861.7,
  breakoutLevel: 875.4,
  entryPrice: 876.0,
  stopPrice: 871.9,
  tp1Price: 880.1,
  tp2Price: 884.2
};

const settings: RiskSettings = {
  riskPerTrade: 0.005,
  dailyMaxLossR: 2,
  maxConsecLosses: 3,
  cooldownMinutes: 60
};

function makeCandles(): CandleBar[] {
  const bars: CandleBar[] = [];
  let price = 868;
  const start = Math.floor(Date.now() / 1000) - 60 * 300;
  for (let i = 0; i < 300; i += 1) {
    const drift = i > 220 ? 0.08 : 0.03;
    const noise = Math.sin(i / 8) * 0.35;
    const open = price;
    const close = open + drift + noise;
    const high = Math.max(open, close) + 0.42;
    const low = Math.min(open, close) - 0.37;
    price = close;
    bars.push({
      time: start + i * 60,
      open: Number(open.toFixed(4)),
      high: Number(high.toFixed(4)),
      low: Number(low.toFixed(4)),
      close: Number(close.toFixed(4))
    });
  }
  return bars;
}

const positions: PositionRow[] = [];

const events: EventLog[] = [
  {
    id: "ev-reset",
    ts: new Date(mockNow).toISOString(),
    state: "IDLE",
    message: "session reset: trade history cleared"
  }
];

const closedTrades: ClosedTrade[] = [];
let candles = makeCandles();
let equityCurve: EquityPoint[] = buildInitialEquityCurve();
status.equityKrw = equityCurve[equityCurve.length - 1]?.equityKrw ?? initialEquityKrw;

function buildInitialEquityCurve(): EquityPoint[] {
  const points: EquityPoint[] = [];
  const start = mockNow - 120 * 60 * 1000;
  for (let i = 0; i < 120; i += 1) {
    points.push({
      ts: new Date(start + i * 60 * 1000).toISOString(),
      equityKrw: initialEquityKrw
    });
  }
  return points;
}

function getLastEquity(): number {
  return equityCurve[equityCurve.length - 1]?.equityKrw ?? initialEquityKrw;
}

function applyEquityPoint(deltaKrw: number): void {
  const latestEquity = Math.max(420000, getLastEquity() + deltaKrw);
  status.equityKrw = latestEquity;
  equityCurve = [
    ...equityCurve.slice(1),
    {
      ts: new Date(mockNow).toISOString(),
      equityKrw: latestEquity
    }
  ];
}

function computeMaxDrawdownPct(points: EquityPoint[]): number {
  let peak = points[0]?.equityKrw ?? initialEquityKrw;
  let maxDd = 0;
  for (const point of points) {
    if (point.equityKrw > peak) peak = point.equityKrw;
    const dd = peak > 0 ? ((peak - point.equityKrw) / peak) * 100 : 0;
    if (dd > maxDd) maxDd = dd;
  }
  return Number(maxDd.toFixed(2));
}

function buildSummary(): PerformanceSummary {
  const wins = closedTrades.filter((trade) => trade.pnlKrw > 0).length;
  const losses = closedTrades.length - wins;
  const avgTradeR = closedTrades.length
    ? closedTrades.reduce((acc, trade) => acc + trade.pnlR, 0) / closedTrades.length
    : 0;
  const netPnlKrw = status.equityKrw - initialEquityKrw;
  const winRatePct = closedTrades.length ? (wins / closedTrades.length) * 100 : 0;

  return {
    initialEquityKrw,
    currentEquityKrw: status.equityKrw,
    netPnlKrw: Math.round(netPnlKrw),
    netReturnPct: Number(((netPnlKrw / initialEquityKrw) * 100).toFixed(2)),
    totalTrades: closedTrades.length,
    wins,
    losses,
    winRatePct: Number(winRatePct.toFixed(1)),
    avgTradeR: Number(avgTradeR.toFixed(3)),
    maxDrawdownPct: computeMaxDrawdownPct(equityCurve)
  };
}

function pushEvent(state: EventLog["state"], message: string): void {
  events.unshift({
    id: `ev-${Date.now()}`,
    ts: new Date(mockNow).toISOString(),
    state,
    message
  });
  if (events.length > 200) {
    events.length = 200;
  }
}

function maybeAddClosedTrade(): number {
  if (tickCounter < 20 || tickCounter % 40 !== 0) return 0;
  const pnlR = Number((Math.sin(tickCounter / 15) * 0.9).toFixed(3));
  const qty = 250 + (tickCounter % 30);
  const entry = candles[candles.length - 3]?.close ?? 878;
  const exit = Number((entry + pnlR * 2.2).toFixed(4));
  const pnlKrw = Math.round((exit - entry) * qty);

  closedTrades.unshift({
    id: `tr-${Date.now()}`,
    openedAt: new Date(mockNow - 14 * 60 * 1000).toISOString(),
    closedAt: new Date(mockNow).toISOString(),
    entryPrice: Number(entry.toFixed(4)),
    exitPrice: exit,
    qty: Number(qty.toFixed(3)),
    pnlKrw,
    pnlR,
    reason: pnlR >= 0 ? "TP2 reached" : "stop hit"
  });
  if (closedTrades.length > 80) {
    closedTrades.length = 80;
  }
  status.dailyRealizedR = Number((status.dailyRealizedR + pnlR).toFixed(3));
  pushEvent("EXIT_PENDING", `trade closed pnlR=${pnlR.toFixed(3)} pnl=${pnlKrw.toLocaleString()} KRW`);
  return pnlKrw;
}

function tickMockState(): void {
  tickCounter += 1;
  mockNow += 3000;
  status.lastUpdated = new Date(mockNow).toISOString();

  const last = candles[candles.length - 1];
  const nextOpen = last.close;
  const wave = Math.sin(candles.length / 5) * 0.28;
  const nextClose = nextOpen + wave;
  const nextHigh = Math.max(nextOpen, nextClose) + 0.42;
  const nextLow = Math.min(nextOpen, nextClose) - 0.37;
  candles = [
    ...candles.slice(1),
    {
      time: last.time + 60,
      open: Number(nextOpen.toFixed(4)),
      high: Number(nextHigh.toFixed(4)),
      low: Number(nextLow.toFixed(4)),
      close: Number(nextClose.toFixed(4))
    }
  ];

  let unrealizedDelta = 0;
  if (positions.length > 0) {
    positions[0].pnlR = Number(((nextClose - positions[0].entryPrice) / 3.8).toFixed(3));
    unrealizedDelta = Math.round(positions[0].pnlR * 120);
  }

  const realizedDelta = maybeAddClosedTrade();
  applyEquityPoint(unrealizedDelta + realizedDelta);
}

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, ms);
  });
}

export async function getMockStatus(): Promise<BotStatus> {
  await wait(80);
  tickMockState();
  return { ...status };
}

export async function getMockPositions(): Promise<PositionRow[]> {
  await wait(60);
  return positions.map((position) => ({ ...position }));
}

export async function getMockEvents(): Promise<EventLog[]> {
  await wait(60);
  return events.map((event) => ({ ...event }));
}

export async function getMockCandles(): Promise<CandleBar[]> {
  await wait(90);
  return candles.map((candle) => ({ ...candle }));
}

export async function getMockLevels(): Promise<StrategyLevels> {
  await wait(40);
  return { ...levels };
}

export async function getMockRiskSettings(): Promise<RiskSettings> {
  await wait(60);
  return { ...settings };
}

export async function patchMockRiskSettings(next: RiskSettings): Promise<RiskSettings> {
  await wait(120);
  settings.riskPerTrade = next.riskPerTrade;
  settings.dailyMaxLossR = next.dailyMaxLossR;
  settings.maxConsecLosses = next.maxConsecLosses;
  settings.cooldownMinutes = next.cooldownMinutes;
  return { ...settings };
}

export async function getMockPerformanceSummary(): Promise<PerformanceSummary> {
  await wait(70);
  return buildSummary();
}

export async function getMockClosedTrades(): Promise<ClosedTrade[]> {
  await wait(70);
  return closedTrades.map((trade) => ({ ...trade }));
}

export async function getMockEquityCurve(): Promise<EquityPoint[]> {
  await wait(70);
  return equityCurve.map((point) => ({ ...point }));
}
