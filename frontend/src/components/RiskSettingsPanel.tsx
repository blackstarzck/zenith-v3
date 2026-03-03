import { memo, useCallback, useEffect } from "react";
import { Button, Card, Form, InputNumber, Space, Typography } from "antd";

import type { RiskSettings } from "../types/dashboard";

interface Props {
  settings: RiskSettings | null;
  saving: boolean;
  onSave: (settings: RiskSettings) => Promise<void>;
}

const RiskSettingsPanelBase = ({ settings, saving, onSave }: Props) => {
  const [form] = Form.useForm<RiskSettings>();

  useEffect(() => {
    if (!settings) return;
    form.setFieldsValue(settings);
  }, [form, settings]);

  const onFinish = useCallback(
    async (values: RiskSettings) => {
      await onSave(values);
    },
    [onSave]
  );

  return (
    <Card className="reveal delay-2 panel-card" title="Risk Settings">
      <Typography.Paragraph type="secondary" style={{ marginBottom: 16 }}>
        Values map directly to strategy parameters. Keep small changes and validate in dry-run first.
      </Typography.Paragraph>
      <Form form={form} layout="vertical" onFinish={onFinish} requiredMark={false}>
        <Space direction="vertical" size={12} style={{ width: "100%" }}>
          <Form.Item<RiskSettings> label="Risk Per Trade" name="riskPerTrade" rules={[{ required: true }]}>
            <InputNumber min={0.001} max={0.02} step={0.001} precision={3} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item<RiskSettings> label="Daily Max Loss (R)" name="dailyMaxLossR" rules={[{ required: true }]}>
            <InputNumber min={0.5} max={5} step={0.5} precision={2} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item<RiskSettings>
            label="Max Consecutive Losses"
            name="maxConsecLosses"
            rules={[{ required: true }]}
          >
            <InputNumber min={1} max={10} step={1} precision={0} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item<RiskSettings> label="Cooldown Minutes" name="cooldownMinutes" rules={[{ required: true }]}>
            <InputNumber min={5} max={360} step={5} precision={0} style={{ width: "100%" }} />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={saving}>
            Save
          </Button>
        </Space>
      </Form>
    </Card>
  );
};

export default memo(RiskSettingsPanelBase);
