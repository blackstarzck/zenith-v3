import { memo, useEffect, useMemo, useRef } from "react";
import { Card } from "antd";
import {
  ColorType,
  createChart,
  isBusinessDay,
  type CandlestickData,
  type IChartApi,
  type ISeriesApi,
  type LineData,
  type Time,
  type UTCTimestamp
} from "lightweight-charts";

import type { CandleBar, StrategyLevels } from "../types/dashboard";

interface Props {
  candles: CandleBar[];
  levels: StrategyLevels | null;
}

const KST_TIMEZONE = "Asia/Seoul";
const VISIBLE_BARS = 120;

function toDateFromChartTime(time: Time): Date {
  if (typeof time === "number") {
    return new Date((time as UTCTimestamp) * 1000);
  }
  if (typeof time === "string") {
    return new Date(`${time}T00:00:00Z`);
  }
  if (isBusinessDay(time)) {
    return new Date(Date.UTC(time.year, time.month - 1, time.day));
  }
  return new Date(0);
}

function formatKstHm(time: Time): string {
  return new Intl.DateTimeFormat("ko-KR", {
    timeZone: KST_TIMEZONE,
    hour: "2-digit",
    minute: "2-digit",
    hour12: false
  }).format(toDateFromChartTime(time));
}

function formatKstCrosshair(time: Time): string {
  return new Intl.DateTimeFormat("ko-KR", {
    timeZone: KST_TIMEZONE,
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false
  }).format(toDateFromChartTime(time));
}

function lineDataFromLevel(level: number | undefined, candles: CandlestickData[]): LineData<Time>[] {
  if (level === undefined) return [];
  return candles.map((candle) => ({
    time: candle.time,
    value: level
  }));
}

const CandleChartBase = ({ candles, levels }: Props) => {
  const chartContainerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const boxHighRef = useRef<ISeriesApi<"Line"> | null>(null);
  const boxLowRef = useRef<ISeriesApi<"Line"> | null>(null);
  const entryRef = useRef<ISeriesApi<"Line"> | null>(null);
  const stopRef = useRef<ISeriesApi<"Line"> | null>(null);
  const tp1Ref = useRef<ISeriesApi<"Line"> | null>(null);
  const tp2Ref = useRef<ISeriesApi<"Line"> | null>(null);
  const isInitialFitRef = useRef<boolean>(false);

  const candleData = useMemo<CandlestickData<Time>[]>(() => {
    return candles.map((bar) => ({
      time: bar.time as Time,
      open: bar.open,
      high: bar.high,
      low: bar.low,
      close: bar.close
    }));
  }, [candles]);

  useEffect(() => {
    if (!chartContainerRef.current) return undefined;

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#ffffff" },
        textColor: "#1a2428"
      },
      localization: {
        locale: "ko-KR",
        timeFormatter: (time: Time) => formatKstCrosshair(time)
      },
      grid: {
        vertLines: { color: "#edf1f3" },
        horzLines: { color: "#edf1f3" }
      },
      rightPriceScale: {
        borderColor: "#d5dee3",
        scaleMargins: {
          top: 0.08,
          bottom: 0.08
        }
      },
      timeScale: {
        borderColor: "#d5dee3",
        timeVisible: true,
        secondsVisible: false,
        barSpacing: 10,
        minBarSpacing: 8,
        rightOffset: 2,
        tickMarkFormatter: (time: Time) => formatKstHm(time)
      },
      crosshair: {
        vertLine: { color: "#264653" },
        horzLine: { color: "#264653" }
      }
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#2a9d8f",
      downColor: "#e76f51",
      borderDownColor: "#e76f51",
      borderUpColor: "#2a9d8f",
      wickDownColor: "#e76f51",
      wickUpColor: "#2a9d8f"
    });
    candleSeries.priceScale().applyOptions({
      autoScale: true,
      scaleMargins: { top: 0.08, bottom: 0.08 }
    });
    const boxHigh = chart.addLineSeries({ color: "#f4a261", lineWidth: 2, lineStyle: 2 });
    const boxLow = chart.addLineSeries({ color: "#f4a261", lineWidth: 2, lineStyle: 2 });
    const entry = chart.addLineSeries({ color: "#2a9d8f", lineWidth: 2 });
    const stop = chart.addLineSeries({ color: "#e63946", lineWidth: 2 });
    const tp1 = chart.addLineSeries({ color: "#1d3557", lineWidth: 2, lineStyle: 1 });
    const tp2 = chart.addLineSeries({ color: "#1d3557", lineWidth: 2, lineStyle: 1 });
    boxHigh.applyOptions({ priceLineVisible: false, lastValueVisible: false });
    boxLow.applyOptions({ priceLineVisible: false, lastValueVisible: false });
    entry.applyOptions({ priceLineVisible: false, lastValueVisible: false });
    stop.applyOptions({ priceLineVisible: false, lastValueVisible: false });
    tp1.applyOptions({ priceLineVisible: false, lastValueVisible: false });
    tp2.applyOptions({ priceLineVisible: false, lastValueVisible: false });

    chartRef.current = chart;
    candleSeriesRef.current = candleSeries;
    boxHighRef.current = boxHigh;
    boxLowRef.current = boxLow;
    entryRef.current = entry;
    stopRef.current = stop;
    tp1Ref.current = tp1;
    tp2Ref.current = tp2;

    const resizeObserver = new ResizeObserver((entries) => {
      const entryRect = entries[0];
      if (!entryRect) return;
      const { width, height } = entryRect.contentRect;
      chart.applyOptions({ width, height: Math.max(280, height) });
    });
    resizeObserver.observe(chartContainerRef.current);

    return () => {
      resizeObserver.disconnect();
      chart.remove();
      chartRef.current = null;
      candleSeriesRef.current = null;
      boxHighRef.current = null;
      boxLowRef.current = null;
      entryRef.current = null;
      stopRef.current = null;
      tp1Ref.current = null;
      tp2Ref.current = null;
    };
  }, []);

  useEffect(() => {
    if (!candleSeriesRef.current || !boxHighRef.current || !boxLowRef.current || !chartRef.current) return;

    candleSeriesRef.current.setData(candleData);
    boxHighRef.current.setData(lineDataFromLevel(levels?.boxHigh, candleData));
    boxLowRef.current.setData(lineDataFromLevel(levels?.boxLow, candleData));
    entryRef.current?.setData(lineDataFromLevel(levels?.entryPrice, candleData));
    stopRef.current?.setData(lineDataFromLevel(levels?.stopPrice, candleData));
    tp1Ref.current?.setData(lineDataFromLevel(levels?.tp1Price, candleData));
    tp2Ref.current?.setData(lineDataFromLevel(levels?.tp2Price, candleData));
    if (candleData.length > 0) {
      const fromIndex = Math.max(0, candleData.length - VISIBLE_BARS);
      chartRef.current.timeScale().setVisibleRange({
        from: candleData[fromIndex].time,
        to: candleData[candleData.length - 1].time
      });
    }
    if (!isInitialFitRef.current) {
      isInitialFitRef.current = true;
    }
    chartRef.current.timeScale().scrollToRealTime();
  }, [candleData, levels]);

  return (
    <Card className="reveal panel-card" title="XRP 1m Candles (KST, lightweight-charts)">
      <div ref={chartContainerRef} style={{ width: "100%", height: 420 }} />
    </Card>
  );
};

export const CandleChart = memo(CandleChartBase);
