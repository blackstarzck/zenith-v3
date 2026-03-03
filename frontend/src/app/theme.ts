import type { ThemeConfig } from "antd";

export const appTheme: ThemeConfig = {
  token: {
    fontFamily: '"IBM Plex Sans", "Noto Sans KR", "Segoe UI", sans-serif',
    colorPrimary: "#2a9d8f",
    colorInfo: "#2a9d8f",
    colorSuccess: "#2a9d8f",
    colorWarning: "#f4a261",
    colorError: "#e76f51",
    colorBgLayout: "#f4f7f8",
    colorBgContainer: "#ffffff",
    colorText: "#1f2a2f",
    borderRadius: 12
  },
  components: {
    Card: {
      bodyPadding: 16
    },
    Tabs: {
      cardBg: "#ffffff"
    },
    Table: {
      headerBg: "#edf6f5"
    }
  }
};
