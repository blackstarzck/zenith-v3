import { memo, useEffect, useMemo, useRef } from "react";
import { Card } from "antd";
import {
  ColorType,
  createChart,
  isBusinessDay,
  type AreaData,
  type IChartApi,
  type ISeriesApi,
  type Time,
  type UTCTimestamp
} from "lightweight-charts";

import type { EquityPoint } from "../types/dashboard";

interface Props {
  points: EquityPoint[];
}

const KST_TIMEZONE = "Asia/Seoul";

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

const EquityCurvePanelBase = ({ points }: Props) => {
  const chartContainerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const areaRef = useRef<ISeriesApi<"Area"> | null>(null);

  const areaData = useMemo<AreaData<Time>[]>(() => {
    return points.map((point) => ({
      time: Math.floor(new Date(point.ts).getTime() / 1000) as Time,
      value: point.equityKrw
    }));
  }, [points]);

  useEffect(() => {
    if (!chartContainerRef.current) return undefined;
    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#ffffff" },
        textColor: "#22343b"
      },
      rightPriceScale: {
        borderColor: "#d5dee3",
        scaleMargins: { top: 0.1, bottom: 0.1 }
      },
      timeScale: {
        borderColor: "#d5dee3",
        timeVisible: true,
        secondsVisible: false,
        tickMarkFormatter: (time: Time) => formatKstHm(time),
        barSpacing: 8,
        minBarSpacing: 6
      },
      grid: {
        vertLines: { color: "#edf1f3" },
        horzLines: { color: "#edf1f3" }
      }
    });

    const area = chart.addAreaSeries({
      topColor: "rgba(42, 157, 143, 0.35)",
      bottomColor: "rgba(42, 157, 143, 0.03)",
      lineColor: "#2a9d8f",
      lineWidth: 2
    });

    chartRef.current = chart;
    areaRef.current = area;

    const resizeObserver = new ResizeObserver((entries) => {
      const rect = entries[0];
      if (!rect) return;
      chart.applyOptions({ width: rect.contentRect.width, height: Math.max(rect.contentRect.height, 260) });
    });
    resizeObserver.observe(chartContainerRef.current);

    return () => {
      resizeObserver.disconnect();
      chart.remove();
      chartRef.current = null;
      areaRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!chartRef.current || !areaRef.current) return;
    areaRef.current.setData(areaData);
    chartRef.current.timeScale().fitContent();
  }, [areaData]);

  return (
    <Card className="reveal delay-1 panel-card" title="Equity Curve (KST)">
      <div ref={chartContainerRef} style={{ width: "100%", height: 280 }} />
    </Card>
  );
};

export const EquityCurvePanel = memo(EquityCurvePanelBase);
