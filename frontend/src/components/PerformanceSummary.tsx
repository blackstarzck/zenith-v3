import { memo, useMemo } from "react";
import { Card, Col, Row, Statistic, Tag, Typography } from "antd";

import type { PerformanceSummary } from "../types/dashboard";

interface Props {
  summary: PerformanceSummary;
}

function formatCurrency(value: number): string {
  return `${value.toLocaleString()} KRW`;
}

const PerformanceSummaryBase = ({ summary }: Props) => {
  const isPositive = summary.netPnlKrw >= 0;
  const items = useMemo(
    () => [
      {
        key: "init",
        title: "Initial Capital",
        value: formatCurrency(summary.initialEquityKrw),
        tone: "default"
      },
      {
        key: "current",
        title: "Current Equity",
        value: formatCurrency(summary.currentEquityKrw),
        tone: "default"
      },
      {
        key: "pnl",
        title: "Net PnL",
        value: formatCurrency(summary.netPnlKrw),
        tone: isPositive ? "positive" : "negative"
      },
      {
        key: "roi",
        title: "Net Return",
        value: `${summary.netReturnPct >= 0 ? "+" : ""}${summary.netReturnPct.toFixed(2)}%`,
        tone: isPositive ? "positive" : "negative"
      },
      {
        key: "win",
        title: "Win Rate",
        value: `${summary.winRatePct.toFixed(1)}%`,
        tone: "default"
      },
      {
        key: "avg-r",
        title: "Avg Trade R",
        value: `${summary.avgTradeR >= 0 ? "+" : ""}${summary.avgTradeR.toFixed(3)} R`,
        tone: summary.avgTradeR >= 0 ? "positive" : "negative"
      },
      {
        key: "trades",
        title: "Total Trades",
        value: summary.totalTrades.toString(),
        tone: "default"
      },
      {
        key: "dd",
        title: "Max Drawdown",
        value: `${summary.maxDrawdownPct.toFixed(2)}%`,
        tone: "negative"
      }
    ],
    [isPositive, summary]
  );

  return (
    <Card className="reveal panel-card" title="Investment Results">
      <Row gutter={[12, 12]}>
        {items.map((item) => (
          <Col xs={12} lg={6} key={item.key}>
            <Statistic
              title={item.title}
              valueRender={() => (
                <Typography.Text
                  className={item.tone === "positive" ? "tone-positive" : item.tone === "negative" ? "tone-negative" : ""}
                  strong
                >
                  {item.value}
                </Typography.Text>
              )}
            />
          </Col>
        ))}
      </Row>
      <div style={{ marginTop: 12 }}>
        <Tag color="green">Wins {summary.wins}</Tag>
        <Tag color="red">Losses {summary.losses}</Tag>
      </div>
    </Card>
  );
};

export const PerformanceSummaryPanel = memo(PerformanceSummaryBase);
