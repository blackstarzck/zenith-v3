import { useCallback, useMemo, useState } from "react";
import { Alert, App, Button, Col, Grid, Layout, Row, Space, Spin, Tabs, Typography } from "antd";
import { ReloadOutlined, SettingOutlined } from "@ant-design/icons";

import { CandleChart } from "../components/CandleChart";
import { ClosedTradesTable } from "../components/ClosedTradesTable";
import { EquityCurvePanel } from "../components/EquityCurvePanel";
import { EventLogPanel } from "../components/EventLogPanel";
import { PerformanceSummaryPanel } from "../components/PerformanceSummary";
import { PositionTable } from "../components/PositionTable";
import RiskSettingsPanel from "../components/RiskSettingsPanel";
import { StatusOverview } from "../components/StatusOverview";
import { useDashboardData } from "../hooks/useDashboardData";
import type { RiskSettings } from "../types/dashboard";

const { Header, Content } = Layout;

export function DashboardPage() {
  const screens = Grid.useBreakpoint();
  const { message } = App.useApp();
  const [saving, setSaving] = useState<boolean>(false);
  const {
    status,
    positions,
    events,
    candles,
    levels,
    performance,
    closedTrades,
    equityCurve,
    settings,
    loading,
    errors,
    saveSettings,
    refreshAll
  } = useDashboardData();

  const handleSaveSettings = useCallback(
    async (next: RiskSettings) => {
      setSaving(true);
      try {
        await saveSettings(next);
        message.success("Settings updated");
      } catch (err) {
        message.error(err instanceof Error ? err.message : "Failed to update settings");
      } finally {
        setSaving(false);
      }
    },
    [message, saveSettings]
  );

  const handleRefresh = useCallback(() => {
    void refreshAll();
  }, [refreshAll]);

  const tabItems = useMemo(
    () => [
      {
        key: "positions",
        label: "Positions",
        children: <PositionTable positions={positions} />
      },
      {
        key: "events",
        label: "Events",
        children: <EventLogPanel events={events} />
      },
      {
        key: "settings",
        label: (
          <Space size={6}>
            <SettingOutlined />
            Settings
          </Space>
        ),
        children: (
          <RiskSettingsPanel settings={settings} saving={saving} onSave={handleSaveSettings} />
        )
      }
    ],
    [events, handleSaveSettings, positions, saving, settings]
  );

  return (
    <Layout className="dashboard-shell">
      <Header className="dashboard-header">
        <Space style={{ width: "100%", justifyContent: "space-between" }}>
          <Space direction="vertical" size={0}>
            <Typography.Title level={screens.md ? 3 : 4} style={{ margin: 0 }}>
              Zenith v2 Control Deck
            </Typography.Title>
            <Typography.Text type="secondary">
              15m/5m/1m breakout-retest monitor with lightweight-charts
            </Typography.Text>
          </Space>
          <Button icon={<ReloadOutlined />} onClick={handleRefresh}>
            Refresh
          </Button>
        </Space>
      </Header>

      <Content className="dashboard-content">
        <Space direction="vertical" size={16} style={{ width: "100%" }}>
          {errors.length > 0 && (
            <Alert
              type="warning"
              showIcon
              message="Some resources failed to load"
              description={errors.join(" | ")}
              className="reveal"
            />
          )}

          {!status || loading ? (
            <div className="loading-wrap">
              <Spin size="large" />
            </div>
          ) : (
            <>
              {performance && <PerformanceSummaryPanel summary={performance} />}
              <StatusOverview status={status} />
              <Row gutter={[16, 16]}>
                <Col xs={24} lg={14}>
                  <EquityCurvePanel points={equityCurve} />
                </Col>
                <Col xs={24} lg={10}>
                  <ClosedTradesTable trades={closedTrades} />
                </Col>
              </Row>
              <Row gutter={[16, 16]}>
                <Col xs={24} lg={16}>
                  <CandleChart candles={candles} levels={levels} />
                </Col>
                <Col xs={24} lg={8}>
                  <Tabs className="reveal delay-1 panel-card" items={tabItems} />
                </Col>
              </Row>
            </>
          )}
        </Space>
      </Content>
    </Layout>
  );
}
