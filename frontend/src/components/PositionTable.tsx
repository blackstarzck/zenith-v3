import { memo, useMemo } from "react";
import { Card, Table, Tag } from "antd";
import type { ColumnsType } from "antd/es/table";

import type { PositionRow } from "../types/dashboard";

interface Props {
  positions: PositionRow[];
}

function formatNumber(value: number, digits = 3): string {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits
  });
}

const PositionTableBase = ({ positions }: Props) => {
  const columns = useMemo<ColumnsType<PositionRow>>(
    () => [
      {
        title: "Opened",
        dataIndex: "openedAt",
        key: "openedAt",
        render: (value: string) => new Date(value).toLocaleTimeString()
      },
      {
        title: "Entry",
        dataIndex: "entryPrice",
        key: "entryPrice",
        render: (value: number) => formatNumber(value, 4)
      },
      {
        title: "Stop",
        dataIndex: "stopPrice",
        key: "stopPrice",
        render: (value: number) => formatNumber(value, 4)
      },
      {
        title: "TP1 / TP2",
        key: "tp",
        render: (_, row) => `${formatNumber(row.tp1Price, 4)} / ${formatNumber(row.tp2Price, 4)}`
      },
      {
        title: "Qty",
        dataIndex: "qtyOpen",
        key: "qtyOpen",
        render: (value: number) => formatNumber(value, 4)
      },
      {
        title: "PnL(R)",
        dataIndex: "pnlR",
        key: "pnlR",
        render: (value: number) => <Tag color={value >= 0 ? "green" : "red"}>{formatNumber(value, 3)}</Tag>
      }
    ],
    []
  );

  return (
    <Card className="reveal delay-2 panel-card" title="Open Positions">
      <Table
        rowKey="id"
        dataSource={positions}
        columns={columns}
        pagination={{ pageSize: 5, hideOnSinglePage: true }}
        size="small"
        scroll={{ x: 780 }}
      />
    </Card>
  );
};

export const PositionTable = memo(PositionTableBase);
