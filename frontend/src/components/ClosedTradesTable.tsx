import { memo, useMemo } from "react";
import { Card, Table, Tag } from "antd";
import type { ColumnsType } from "antd/es/table";

import type { ClosedTrade } from "../types/dashboard";

interface Props {
  trades: ClosedTrade[];
}

function formatNumber(value: number, digits: number): string {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits
  });
}

const ClosedTradesTableBase = ({ trades }: Props) => {
  const columns = useMemo<ColumnsType<ClosedTrade>>(
    () => [
      {
        title: "Closed",
        key: "closedAt",
        dataIndex: "closedAt",
        width: 90,
        render: (value: string) => new Date(value).toLocaleTimeString()
      },
      {
        title: "Entry / Exit",
        key: "price",
        width: 170,
        render: (_, row) => `${formatNumber(row.entryPrice, 3)} / ${formatNumber(row.exitPrice, 3)}`
      },
      {
        title: "Qty",
        key: "qty",
        dataIndex: "qty",
        width: 100,
        render: (value: number) => formatNumber(value, 3)
      },
      {
        title: "PnL",
        key: "pnl",
        width: 150,
        render: (_, row) => {
          const positive = row.pnlKrw >= 0;
          return (
            <Tag color={positive ? "green" : "red"}>
              {positive ? "+" : ""}
              {row.pnlKrw.toLocaleString()} KRW ({row.pnlR.toFixed(3)}R)
            </Tag>
          );
        }
      },
      {
        title: "Reason",
        key: "reason",
        dataIndex: "reason",
        ellipsis: true
      }
    ],
    []
  );

  return (
    <Card className="reveal delay-2 panel-card" title="Recent Closed Trades">
      <Table
        rowKey="id"
        dataSource={trades}
        columns={columns}
        size="small"
        pagination={{ pageSize: 8 }}
        scroll={{ x: 760 }}
      />
    </Card>
  );
};

export const ClosedTradesTable = memo(ClosedTradesTableBase);
