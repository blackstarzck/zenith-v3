import { useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowDownOutlined,
  ArrowUpOutlined,
  FundOutlined,
  PauseCircleOutlined,
  SafetyOutlined,
} from '@ant-design/icons'
import {
  Badge,
  Button,
  Card,
  Col,
  ConfigProvider,
  Progress,
  Row,
  Segmented,
  Space,
  Statistic,
  Table,
  Tag,
  Typography,
} from 'antd'
import {
  CandlestickSeries,
  ColorType,
  HistogramSeries,
  type IChartApi,
  type Time,
  type UTCTimestamp,
  createChart,
} from 'lightweight-charts'

type CandlePoint = {
  time: UTCTimestamp
  open: number
  high: number
  low: number
  close: number
  volume: number
}

type TradeLog = {
  key: string
  time: string
  side: 'BUY' | 'SELL'
  price: number
  qty: number
  pnlR: number
  state: string
}

type UpbitMinuteCandle = {
  timestamp: number
  opening_price: number
  high_price: number
  low_price: number
  trade_price: number
  candle_acc_trade_volume: number
}

type SupabaseExecutionRow = {
  id: number
  event_ts: string
  action: string
  state: string
  reason: string
  candle_close: number
  daily_realized_r: number
  position: {
    qty?: number
  } | null
}

const kstTimeFormatter = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
})

function formatChartTimeToKst(time: Time): string {
  if (typeof time === 'number') {
    return kstTimeFormatter.format(new Date(time * 1000))
  }
  if (typeof time === 'string') {
    return time
  }
  const y = String(time.year)
  const m = String(time.month).padStart(2, '0')
  const d = String(time.day).padStart(2, '0')
  return `${y}-${m}-${d}`
}

const EXECUTION_ACTIONS = new Set([
  'BUY_FILLED',
  'SELL_PARTIAL',
  'SELL_ALL',
  '매수 체결',
  '부분 매도',
  '전량 매도',
])

function formatIsoToKstClock(iso: string): string {
  return new Intl.DateTimeFormat('ko-KR', {
    timeZone: 'Asia/Seoul',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(new Date(iso))
}

function toTradeLog(row: SupabaseExecutionRow): TradeLog {
  const isBuy = row.action.includes('BUY') || row.action.includes('매수')
  const qty = typeof row.position?.qty === 'number' ? row.position.qty : 0
  const state = row.state || row.reason || '-'

  return {
    key: String(row.id),
    time: formatIsoToKstClock(row.event_ts),
    side: isBuy ? 'BUY' : 'SELL',
    price: row.candle_close,
    qty,
    pnlR: 0,
    state,
  }
}

function StrategyChart({ data }: { data: CandlePoint[] }) {
  const containerRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (!containerRef.current) {
      return
    }

    const chart: IChartApi = createChart(containerRef.current, {
      width: containerRef.current.clientWidth,
      height: 360,
      layout: {
        background: { type: ColorType.Solid, color: '#f8fafc' },
        textColor: '#334155',
      },
      rightPriceScale: {
        borderVisible: false,
      },
      timeScale: {
        borderVisible: false,
        timeVisible: true,
        tickMarkFormatter: (time: Time) => formatChartTimeToKst(time),
      },
      localization: {
        locale: 'ko-KR',
        timeFormatter: (time: Time) => formatChartTimeToKst(time),
      },
      grid: {
        vertLines: { color: '#e2e8f0' },
        horzLines: { color: '#e2e8f0' },
      },
    })

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#16a34a',
      downColor: '#dc2626',
      borderVisible: false,
      wickUpColor: '#16a34a',
      wickDownColor: '#dc2626',
    })

    candleSeries.setData(
      data.map((item) => ({
        time: item.time,
        open: item.open,
        high: item.high,
        low: item.low,
        close: item.close,
      })),
    )

    const volumeSeries = chart.addSeries(HistogramSeries, {
      color: '#7c3aed66',
      priceFormat: { type: 'volume' },
      priceScaleId: 'volume',
    })

    chart.priceScale('volume').applyOptions({
      scaleMargins: {
        top: 0.8,
        bottom: 0,
      },
    })

    volumeSeries.setData(
      data.map((item) => ({
        time: item.time,
        value: item.volume,
        color: item.close >= item.open ? '#22c55e66' : '#ef444466',
      })),
    )

    chart.timeScale().fitContent()

    const observer = new ResizeObserver((entries) => {
      const entry = entries[0]
      if (!entry) {
        return
      }
      chart.resize(entry.contentRect.width, 360)
    })

    observer.observe(containerRef.current)

    return () => {
      observer.disconnect()
      chart.remove()
    }
  }, [data])

  return <div ref={containerRef} className="chart-area" />
}

function App() {
  const [chartData, setChartData] = useState<CandlePoint[]>([])
  const [loadingPrice, setLoadingPrice] = useState<boolean>(true)
  const [priceError, setPriceError] = useState<string>('')
  const [tradeLogs, setTradeLogs] = useState<TradeLog[]>([])
  const [loadingTrades, setLoadingTrades] = useState<boolean>(true)
  const [tradeError, setTradeError] = useState<string>('')
  const [dailyPnlR, setDailyPnlR] = useState<number>(0)
  const winRate = useMemo(() => 71.4, [])
  const currentPrice = useMemo(() => {
    if (chartData.length === 0) {
      return 0
    }
    return chartData[chartData.length - 1].close
  }, [chartData])

  const dailyLossLimitR = 2
  const dailyLossUsedPercent = useMemo(() => {
    const used = Math.min(Math.abs(dailyPnlR), dailyLossLimitR)
    return (used / dailyLossLimitR) * 100
  }, [dailyPnlR])

  useEffect(() => {
    let mounted = true

    const fetchUpbitCandles = async () => {
      try {
        const response = await fetch('https://api.upbit.com/v1/candles/minutes/1?market=KRW-XRP&count=180')
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`)
        }

        const payload = (await response.json()) as UpbitMinuteCandle[]
        const parsed = payload
          .slice()
          .reverse()
          .map((item) => ({
            time: Math.floor(item.timestamp / 1000) as UTCTimestamp,
            open: item.opening_price,
            high: item.high_price,
            low: item.low_price,
            close: item.trade_price,
            volume: item.candle_acc_trade_volume,
          }))

        if (!mounted) {
          return
        }

        setChartData(parsed)
        setPriceError('')
      } catch (error) {
        if (!mounted) {
          return
        }
        const message = error instanceof Error ? error.message : '알 수 없는 오류'
        setPriceError(`업비트 시세 조회 실패: ${message}`)
      } finally {
        if (mounted) {
          setLoadingPrice(false)
        }
      }
    }

    void fetchUpbitCandles()
    const timer = window.setInterval(() => {
      void fetchUpbitCandles()
    }, 5000)

    return () => {
      mounted = false
      window.clearInterval(timer)
    }
  }, [])

  useEffect(() => {
    let mounted = true

    const supabaseUrl = (import.meta.env.VITE_SUPABASE_URL as string | undefined) || ''
    const supabaseKey =
      (import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string | undefined) ||
      (import.meta.env.VITE_SUPABASE_KEY as string | undefined) ||
      ''

    if (!supabaseUrl || !supabaseKey) {
      setTradeError('프론트 환경변수 누락: VITE_SUPABASE_URL / VITE_SUPABASE_PUBLISHABLE_KEY 확인')
      setLoadingTrades(false)
      return
    }

    const fetchTrades = async () => {
      try {
        const endpoint = `${supabaseUrl.replace(/\/$/, '')}/rest/v1/trading_events?select=id,event_ts,action,state,reason,candle_close,daily_realized_r,position&order=event_ts.desc&limit=100`
        const response = await fetch(endpoint, {
          headers: {
            apikey: supabaseKey,
            Authorization: `Bearer ${supabaseKey}`,
          },
        })
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`)
        }

        const rows = (await response.json()) as SupabaseExecutionRow[]
        const executions = rows.filter((row) => EXECUTION_ACTIONS.has(row.action)).slice(0, 20)
        if (!mounted) {
          return
        }

        setTradeLogs(executions.map(toTradeLog))
        setDailyPnlR(rows.length > 0 ? rows[0].daily_realized_r : 0)
        setTradeError('')
      } catch (error) {
        if (!mounted) {
          return
        }
        const message = error instanceof Error ? error.message : '알 수 없는 오류'
        setTradeError(`체결 내역 조회 실패: ${message}`)
        setDailyPnlR(0)
      } finally {
        if (mounted) {
          setLoadingTrades(false)
        }
      }
    }

    void fetchTrades()
    const timer = window.setInterval(() => {
      void fetchTrades()
    }, 5000)

    return () => {
      mounted = false
      window.clearInterval(timer)
    }
  }, [])

  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: '#0f766e',
          borderRadius: 12,
          fontFamily: 'Pretendard, Inter, Segoe UI, sans-serif',
        },
      }}
    >
      <div className="dashboard-shell">
        <header className="hero">
          <div>
            <Typography.Title level={2} style={{ margin: 0 }}>
              제니스 XRP 자동매매 대시보드
            </Typography.Title>
            <Typography.Text type="secondary">
              15분 추세 + 5분 압축 돌파 + 1분 리테스트 실행 현황
            </Typography.Text>
          </div>
          <Space>
            <Segmented options={['실시간', '모의', '백테스트']} defaultValue="모의" />
            <Button type="primary" icon={<FundOutlined />}>전략 실행</Button>
            <Button icon={<PauseCircleOutlined />}>일시 정지</Button>
          </Space>
        </header>

        <Row gutter={[16, 16]}>
          <Col xs={24} md={12} xl={6}>
            <Card>
              <Statistic title="총 자산" value={1012450} precision={0} prefix="KRW" />
            </Card>
          </Col>
          <Col xs={24} md={12} xl={6}>
            <Card>
              <Statistic
                title="일일 손익 (R)"
                value={dailyPnlR}
                precision={2}
                prefix={dailyPnlR >= 0 ? <ArrowUpOutlined /> : <ArrowDownOutlined />}
                valueStyle={{ color: dailyPnlR >= 0 ? '#16a34a' : '#dc2626' }}
              />
            </Card>
          </Col>
          <Col xs={24} md={12} xl={6}>
            <Card>
              <Statistic title="모드" value="추세" prefix={<SafetyOutlined />} />
            </Card>
          </Col>
          <Col xs={24} md={12} xl={6}>
            <Card>
              <Statistic
                title="현재 리플 가격"
                value={currentPrice}
                precision={1}
                suffix="원"
                prefix={<ArrowDownOutlined />}
                valueStyle={{ color: '#0f766e' }}
                loading={loadingPrice}
              />
            </Card>
          </Col>
        </Row>

        <Row gutter={[16, 16]}>
          <Col xs={24} xl={16}>
            <Card
              title="XRP/KRW 실행 차트"
              extra={
                <Badge
                  status={priceError ? 'error' : 'processing'}
                  text={priceError ? '시세 동기화 오류' : '업비트 1분봉 동기화'}
                />
              }
            >
              <StrategyChart data={chartData} />
              {priceError ? (
                <Typography.Text type="danger" style={{ marginTop: 8, display: 'block' }}>
                  {priceError}
                </Typography.Text>
              ) : null}
            </Card>
          </Col>
          <Col xs={24} xl={8}>
            <Card title="리스크 게이트">
              <Space direction="vertical" size="large" style={{ width: '100%' }}>
                <div>
                  <Typography.Text>일일 손실 제한 (-2R)</Typography.Text>
                  <Progress percent={dailyLossUsedPercent} status="active" showInfo={false} strokeColor="#ef4444" />
                  <Typography.Text type="secondary">사용: {dailyPnlR.toFixed(2)}R / -{dailyLossLimitR.toFixed(1)}R</Typography.Text>
                </div>
                <div>
                  <Typography.Text>승률</Typography.Text>
                  <Progress percent={winRate} showInfo={false} strokeColor="#0f766e" />
                  <Typography.Text type="secondary">최근 14회 거래 기준</Typography.Text>
                </div>
                <div>
                  <Typography.Text>상태 머신</Typography.Text>
                  <div className="tag-wrap">
                    <Tag color="green">포지션 보유</Tag>
                    <Tag color="cyan">트레일링: 활성</Tag>
                    <Tag color="gold">1차 익절 완료</Tag>
                  </div>
                </div>
              </Space>
            </Card>
          </Col>
        </Row>

        <Card title="최근 체결 내역">
          <Table<TradeLog>
            loading={loadingTrades}
            locale={{ emptyText: tradeError || '체결 데이터가 없습니다.' }}
            pagination={false}
            dataSource={tradeLogs}
            columns={[
              { title: '시간', dataIndex: 'time', key: 'time' },
              {
                title: '구분',
                dataIndex: 'side',
                key: 'side',
                render: (value: TradeLog['side']) => (
                  <Tag color={value === 'BUY' ? 'green' : 'red'}>{value === 'BUY' ? '매수' : '매도'}</Tag>
                ),
              },
              { title: '가격', dataIndex: 'price', key: 'price' },
              { title: '수량', dataIndex: 'qty', key: 'qty' },
              {
                title: '손익 (R)',
                dataIndex: 'pnlR',
                key: 'pnlR',
                render: (value: number) => (
                  <Typography.Text style={{ color: value >= 0 ? '#16a34a' : '#dc2626' }}>
                    {value.toFixed(2)}R
                  </Typography.Text>
                ),
              },
              { title: '상태', dataIndex: 'state', key: 'state' },
            ]}
          />
        </Card>
      </div>
    </ConfigProvider>
  )
}

export default App
