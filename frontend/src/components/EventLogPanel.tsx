import { memo, useDeferredValue, useMemo, useState } from "react";
import { Card, Input, Space, Table, Tag, Typography } from "antd";
import type { ColumnsType } from "antd/es/table";

import type { EventLog } from "../types/dashboard";

interface Props {
  events: EventLog[];
}

const columns: ColumnsType<EventLog> = [
  {
    title: "Time",
    dataIndex: "ts",
    key: "ts",
    width: 120,
    render: (value: string) => new Date(value).toLocaleTimeString()
  },
  {
    title: "State",
    dataIndex: "state",
    key: "state",
    width: 180,
    render: (value: EventLog["state"]) => <Tag>{value}</Tag>
  },
  {
    title: "Message",
    dataIndex: "message",
    key: "message",
    ellipsis: true
  }
];

const EventLogPanelBase = ({ events }: Props) => {
  const [query, setQuery] = useState<string>("");
  const deferredQuery = useDeferredValue(query);

  const filtered = useMemo(() => {
    const q = deferredQuery.trim().toLowerCase();
    if (!q) return events;
    return events.filter((event) => {
      return (
        event.state.toLowerCase().includes(q) ||
        event.message.toLowerCase().includes(q) ||
        new Date(event.ts).toLocaleTimeString().toLowerCase().includes(q)
      );
    });
  }, [deferredQuery, events]);

  return (
    <Card className="reveal delay-3 panel-card" title="Event Logs">
      <Space direction="vertical" size={10} style={{ width: "100%" }}>
        <Input.Search
          allowClear
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Filter state or message"
        />
        <Typography.Text type="secondary">
          Showing {filtered.length} / {events.length}
        </Typography.Text>
        <Table
          rowKey="id"
          size="small"
          dataSource={filtered}
          columns={columns}
          pagination={{ pageSize: 8 }}
          scroll={{ x: 720 }}
        />
      </Space>
    </Card>
  );
};

export const EventLogPanel = memo(EventLogPanelBase);
