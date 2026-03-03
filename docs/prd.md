좋아. 아래는 너가 말한 **15m/5m/1m 기반 XRP 단타를 자동매매로 “완전 정형화”**한 설계서야.
(“전략 개념”이 아니라 **변수/조건/상태/주문/예외**까지 코드로 바로 옮길 수 있게 작성)

> 전제: 업비트 현물 기준(롱만). “숏”은 **진입 금지(관망)** 또는 **보유분 매도(청산)**로 처리.

---

## 0) 입력 데이터와 기본 정의

### 입력 스트림(업비트 WS)

* `candle.1m` (필수)
* `trade` (선택: 체결강도)
* `orderbook` (선택: 호가 불균형)

내부에서 1m → 5m/15m 리샘플링 생성.

### 캔들 구조

각 TF 캔들: `open, high, low, close, volume, ts_end`

### 지표

* `EMA(tf, period)`
* `ATR(tf, period)` : True Range 기반
* `BBWidth(tf, period=20, k=2)` : (Upper-Lower)/Middle
* `VWAP(tf, window)` : window 내 (Σ(price*vol)/Σvol), price=(H+L+C)/3

---

## 1) 파라미터(전부 고정값으로 시작 → 나중에 최적화)

### 리스크/운영

* `RISK_PER_TRADE = 0.005` (계좌의 0.5%)
* `DAILY_MAX_LOSS_R = 2.0` (하루 -2R 이면 중단)
* `MAX_CONSEC_LOSSES = 3` (3연패면 쿨다운)
* `COOLDOWN_MINUTES = 60`

### 트렌드 필터(15m)

* `EMA_FAST = 20`
* `EMA_SLOW = 50`
* `TREND_SLOPE_LOOKBACK = 6` (15m 6개=90분)
* `SLOPE_MIN = 0` (>=0이면 상승 기울기 허용)

### 5m 압축 탐지

* `COMP_LOOKBACK = 12` (5m 12개=60분)
* `ATR_SHRINK_RATIO = 0.75`

  * 최근 ATR(14)의 평균이 과거 대비 25% 이상 감소하면 “압축”
* `BBW_SHRINK_RATIO = 0.75`
* `VOL_SHRINK_RATIO = 0.80`

### 5m 돌파 확인

* `BREAKOUT_BUFFER_ATR = 0.10` (5m ATR의 10% 만큼 위로 뚫어야 인정)
* `BREAKOUT_VOL_SPIKE = 1.5` (거래량이 5m 평균 대비 1.5배 이상)

### 1m 리테스트 진입

* `RETEST_MAX_BARS = 10` (돌파 후 10분 안에만)
* `RETEST_TOL_ATR = 0.20` (1m ATR의 20% 이내로 돌파레벨 재접근)
* `CONFIRM_BOS = true` (1m 미니 구조 고점 갱신 필요)

### 청산/익절

* `TP1_R = 1.0` (1R에서 50% 익절)
* `TP1_PARTIAL = 0.5`
* `TP2_R = 2.0` (2R 전량 청산)
* `TRAIL_OB = true` (1m 미니 OB/스윙 저점 기반 트레일)

### 옵션(호가/체결 필터)

* `USE_ORDERBOOK_FILTER = true`
* `ORDERBOOK_IMBALANCE_TH = 0.58` (bid/(bid+ask))
* `USE_TRADE_FILTER = false` (처음엔 꺼도 됨)

---

## 2) 레짐(모드) 정의: TREND / RANGE / NO_TRADE

### TREND_MODE(상승만 거래)

다음 모두 만족 시:

1. `EMA15m(20) > EMA15m(50)`
2. `slope(EMA15m(20), lookback=6) >= SLOPE_MIN`
3. 15m ATR이 “0에 가까운 죽은 장”이 아님 (예: ATR15m > 최근 30일 하위 20% 같은 필터는 나중에 추가)

### RANGE_MODE

* TREND_MODE가 아니고,
* 변동성(ATR15m)이 일정 수준 이상이면 RANGE_MODE
* RANGE_MODE에서는 **추세 돌파 전략 사용 금지**, 평균회귀(VWAP)만 사용(옵션)

### NO_TRADE

* DAILY_MAX_LOSS 도달, 쿨다운 중, 최소 주문금액 미달, 변동성 부족 등

---

## 3) 상태 머신(State Machine)

### 상태 목록

* `IDLE`
* `WAIT_COMPRESSION` (5m 압축 대기)
* `WAIT_BREAKOUT` (압축 구간 상/하단 감시)
* `WAIT_RETEST` (돌파 후 되돌림 대기)
* `ENTER_PENDING`
* `IN_POSITION`
* `EXIT_PENDING`
* `COOLDOWN`
* `HALT_DAILY` (당일 중단)

### 전이 개요

* IDLE → WAIT_COMPRESSION (TREND_MODE일 때만)
* WAIT_COMPRESSION → WAIT_BREAKOUT (압축 감지)
* WAIT_BREAKOUT → WAIT_RETEST (상방 돌파 감지)
* WAIT_RETEST → ENTER_PENDING (리테스트+확인)
* ENTER_PENDING → IN_POSITION (체결 완료)
* IN_POSITION → EXIT_PENDING (부분익절/손절/트레일 조건)
* EXIT_PENDING → IDLE (포지션 종료)
* ANY → HALT_DAILY (일일 손실 제한)
* ANY → COOLDOWN (연패 조건)

---

## 4) 신호 생성 로직 (정형 조건)

### 4.1 5m 압축 구간 감지 (Compression)

`isCompression5m = true` if ALL:

1. `mean(ATR5m(14) over last COMP_LOOKBACK) <= ATR_SHRINK_RATIO * mean(ATR5m(14) over prev COMP_LOOKBACK)`
2. `mean(BBWidth5m over last COMP_LOOKBACK) <= BBW_SHRINK_RATIO * mean(BBWidth5m over prev COMP_LOOKBACK)`
3. `mean(Vol5m over last COMP_LOOKBACK) <= VOL_SHRINK_RATIO * mean(Vol5m over prev COMP_LOOKBACK)`

압축 구간 박스:

* `boxHigh = max(high5m over last COMP_LOOKBACK)`
* `boxLow  = min(low5m over last COMP_LOOKBACK)`
* `boxMid  = (boxHigh+boxLow)/2`

### 4.2 5m 상방 돌파(Breakout Up)

`isBreakoutUp = true` if ALL:

1. `close5m_now > boxHigh + BREAKOUT_BUFFER_ATR * ATR5m_now`
2. `vol5m_now >= BREAKOUT_VOL_SPIKE * mean(vol5m over last 20)`
3. (옵션) `USE_ORDERBOOK_FILTER => imbalance_now >= ORDERBOOK_IMBALANCE_TH`

> 업비트 현물이라 롱만: 하방 이탈은 “거래 금지” 또는 “보유분 리스크 컷” 정도로만 사용.

### 4.3 1m 리테스트 진입 트리거 (Retest Entry)

BreakoutUp가 발생하면:

* `breakoutLevel = boxHigh`
* `t_breakout = now`

`isRetest = true` if within `RETEST_MAX_BARS` minutes AND:

1. `low1m` 또는 `close1m`가 `breakoutLevel`에 재접근
   `abs(close1m - breakoutLevel) <= RETEST_TOL_ATR * ATR1m_now`
2. 리테스트 중 `close1m`가 다시 `breakoutLevel` 위에서 마감(=reclaim)
3. 확인(선택):

   * `CONFIRM_BOS`: 1m에서 “리테스트 이후” 직전 미니 고점 갱신
   * 구현 간단버전: `close1m_now > high1m_prev` (직전봉 고점 돌파)

---

## 5) 주문/포지션 사이징(필수 정형)

### 5.1 손절가(Stop)

리테스트 진입 시:

* `stop = minSwingLow1m_since_breakout - buffer`

  * buffer = `0.1 * ATR1m_now` (너무 타이트 방지)

스윙저점 정의(간단):

* 최근 5개 1m 중 최저 low, 또는
* pivot low(좌우 2개보다 낮음) 중 가장 최근

### 5.2 1R 계산

* `R = entry - stop`

### 5.3 수량 계산

* `risk_amount = equity * RISK_PER_TRADE`
* `qty = risk_amount / R`

현물 제약:

* 최소주문금액 미만이면 `NO_TRADE`
* 호가단위/수량단위에 맞게 qty 내림

### 5.4 주문 방식(권장)

* 진입: **지정가**(리테스트 레벨 근처) + 타임아웃

  * `if not filled within 60s -> cancel -> back to WAIT_RETEST (단, RETEST_MAX_BARS 내)`
* 손절: 시장가/지정가 혼합(업비트 주문 제약에 맞게)
* 익절: TP1/TP2는 지정가

---

## 6) 포지션 관리(청산 규칙 완전 정형)

### 6.1 즉시 손절

* `close1m < stop` 또는 실시간 가격이 stop 터치 → 전량 청산

### 6.2 TP1 부분익절

* 가격이 `entry + TP1_R * R` 도달 시:

  * `sell qty * TP1_PARTIAL`
  * 남은 포지션에 대해:

    * (옵션A) 스탑을 `entry`로 올림(BE)
    * (옵션B) 스탑은 유지(더 큰 파동 노림)
  * 추천은 옵션A(자동매매 안정성↑)

### 6.3 TP2 전량익절

* 가격이 `entry + TP2_R * R` 도달 시 전량 청산

### 6.4 트레일(선택, 추천)

TP1 이후에만 활성:

* 1m 스윙저점(또는 미니 OB) 갱신 시

  * `stop = max(stop, new_swing_low - 0.1*ATR1m)`
* 단, stop이 entry 아래로 내려가면 안 됨(고정)

### 6.5 “박스 재진입” 무효화 컷

* `close5m`가 `boxHigh` 아래로 재진입하면
  → 남은 포지션 전량 청산 (거짓돌파 방지)

---

## 7) 운영 리스크 규칙(중요)

### 7.1 일일 손실 제한

* `daily_realized_R <= -DAILY_MAX_LOSS_R` 이면:

  * `HALT_DAILY` 전환(그날 신규 진입 금지)

### 7.2 연패 쿨다운

* 연속 손실 횟수 `>= MAX_CONSEC_LOSSES`:

  * `COOLDOWN` 진입 후 `COOLDOWN_MINUTES` 동안 신규 진입 금지

### 7.3 슬리피지/수수료 감안 필터(권장)

* `R`(손절 거리)이 너무 짧으면(예: R < 0.15% of price)
  → 비용에 먹히므로 거래 금지

---

## 8) (옵션) RANGE_MODE용 1m 평균회귀 스캘핑 규칙

TREND_MODE가 아닐 때 “기회주의적으로” 쓰는 보조 전략.

### 조건(롱만)

* `dev = (close1m - VWAP20_1m) / ATR14_1m`
* `dev <= -1.2`
* 1m에서 “하락 둔화”(close가 직전 low 갱신 실패 + 양봉 전환)

손절:

* 직전 저점 - 0.1ATR

익절:

* VWAP 도달 시 전량

> 단, 이건 메인보다 난이도↑. MVP는 TREND_MODE만 먼저 추천.

---

## 9) 의사코드(Pseudocode) – 그대로 코드로 옮기기 쉽게

```pseudo
onEveryNew1mCandle():
  updateIndicators(1m, 5m, 15m)
  updateDailyPnLAndRiskGates()

  if state in {HALT_DAILY, COOLDOWN}:
      if gateExpired(): state = IDLE
      return

  mode = getModeFrom15m()

  if mode != TREND_MODE:
      state = IDLE
      return

  switch(state):

    case IDLE:
      resetSetup()
      state = WAIT_COMPRESSION

    case WAIT_COMPRESSION:
      if isCompression5m():
         setBox(boxHigh, boxLow)
         state = WAIT_BREAKOUT

    case WAIT_BREAKOUT:
      if isBreakoutUp5m(boxHigh):
         breakoutLevel = boxHigh
         t_breakout = now
         state = WAIT_RETEST
      else if compressionInvalidated():  // 예: 박스 확장/볼륨 증가
         state = WAIT_COMPRESSION

    case WAIT_RETEST:
      if minutesSince(t_breakout) > RETEST_MAX_BARS:
         state = WAIT_COMPRESSION
         break

      if isRetestEntry1m(breakoutLevel):
         entry = currentPriceOrLimitPrice()
         stop = calcStop1m()
         R = entry - stop
         if R too small or minOrderFail(): state = WAIT_COMPRESSION; break

         qty = (equity * RISK_PER_TRADE) / R
         placeLimitBuy(entry, qty, timeout=60s)
         state = ENTER_PENDING

    case ENTER_PENDING:
      if orderFilled():
         placeStopLoss(stop, qty)
         placeTP1(entry + TP1_R*R, qty*TP1_PARTIAL)
         placeTP2(entry + TP2_R*R, qty*(1-TP1_PARTIAL))
         state = IN_POSITION
      else if orderTimeoutOrCanceled():
         state = WAIT_RETEST

    case IN_POSITION:
      if price <= stop: marketSellAll(); state = EXIT_PENDING
      else:
         if TP1Filled() and not movedToBE:
             moveStopTo(entry)  // 추천
         if close5m < boxHigh: sellAll(); state = EXIT_PENDING
         if TRAIL_OB and TP1Filled():
             newStop = calcTrailingStop1m()
             if newStop > stop: modifyStop(newStop)

      if positionClosed():
         updateConsecutiveLosses()
         if dailyLossExceeded(): state = HALT_DAILY
         else if consecLossesExceeded(): state = COOLDOWN
         else state = IDLE
```

---

## 10) MVP 구현 우선순위(가장 빨리 돈 되는 순서)

1. **1m 수집 → 5m/15m 리샘플**
2. 15m TREND_MODE 필터(EMA)
3. 5m 압축 + 박스 생성
4. 5m 돌파 감지
5. 1m 리테스트 진입
6. 고정 손절 + TP1/TP2
7. 일일 손실 제한/쿨다운
8. (그 다음) orderbook/체결 필터

---