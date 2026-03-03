import { memo, useMemo } from "react";
import { Card, Col, Row, Space, Statistic, Tag, Typography } from "antd";

import type { BotStatus } from "../types/dashboard";

interface Props {
  status: BotStatus;
}

function stateColor(state: BotStatus["state"]): string {
  if (state === "IN_POSITION") return "green";
  if (state === "HALT_DAILY") return "red";
  if (state === "COOLDOWN") return "gold";
  return "blue";
}

const StatusOverviewBase = ({ status }: Props) => {
  const cards = useMemo(
    () => [
      { title: "Equity", value: status.equityKrw, precision: 0, suffix: " KRW" },
      { title: "Daily R", value: status.dailyRealizedR, precision: 3, suffix: " R" },
      { title: "Consec Loss", value: status.consecutiveLosses, precision: 0, suffix: "" }
    ],
    [status.consecutiveLosses, status.dailyRealizedR, status.equityKrw]
  );

  return (
    <Card className="reveal delay-1 panel-card">
      <Space direction="vertical" size={14} style={{ width: "100%" }}>
        <Space wrap size={10}>
          <Typography.Text type="secondary">{status.market}</Typography.Text>
          <Tag color={stateColor(status.state)}>{status.state}</Tag>
          <Tag color={status.mode === "TREND_MODE" ? "cyan" : "default"}>{status.mode}</Tag>
        </Space>
        <Row gutter={[12, 12]}>
          {cards.map((card) => (
            <Col xs={24} sm={8} key={card.title}>
              <Statistic
                title={card.title}
                value={card.value}
                precision={card.precision}
                suffix={card.suffix}
                valueStyle={{ fontSize: 22 }}
              />
            </Col>
          ))}
        </Row>
      </Space>
    </Card>
  );
};

export const StatusOverview = memo(StatusOverviewBase);
