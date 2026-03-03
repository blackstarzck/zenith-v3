import { App as AntApp, ConfigProvider } from "antd";

import { DashboardPage } from "../pages/DashboardPage";
import { appTheme } from "./theme";

export function App() {
  return (
    <ConfigProvider theme={appTheme}>
      <AntApp>
        <DashboardPage />
      </AntApp>
    </ConfigProvider>
  );
}
