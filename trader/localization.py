from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")

STATE_KO = {
    "IDLE": "대기",
    "WAIT_COMPRESSION": "압축 대기",
    "WAIT_BREAKOUT": "돌파 대기",
    "WAIT_RETEST": "리테스트 대기",
    "ENTER_PENDING": "진입 주문 대기",
    "IN_POSITION": "포지션 보유",
    "EXIT_PENDING": "청산 대기",
    "COOLDOWN": "쿨다운",
    "HALT_DAILY": "일일 중단",
}

ACTION_KO = {
    "HOLD": "관망",
    "BUY": "매수",
    "PLACE_BUY_LIMIT": "지정가 매수 대기",
    "BUY_FILLED": "매수 체결",
    "CANCEL_BUY": "매수 취소",
    "SELL_PARTIAL": "부분 매도",
    "SELL_ALL": "전량 매도",
}

MODE_KO = {
    "TREND": "추세",
    "RANGE": "횡보",
    "NO_TRADE": "거래 금지",
}

REASON_KO = {
    "Risk gate active": "리스크 게이트 활성화",
    "Start trend setup": "추세 세팅 시작",
    "Compression found": "압축 구간 감지",
    "Waiting compression": "압축 대기 중",
    "Breakout detected": "돌파 감지",
    "Waiting breakout": "돌파 대기 중",
    "Invalid setup reset": "세팅 오류로 초기화",
    "Retest timeout": "리테스트 시간 초과",
    "Waiting retest": "리테스트 대기 중",
    "Bad stop": "손절가 계산 실패",
    "R too small": "R 값이 너무 작음",
    "Qty invalid": "주문 수량 계산 실패",
    "Retest entry pending": "리테스트 진입 주문 대기",
    "No transition": "상태 전이 없음",
    "Missing pending order": "대기 주문 없음",
    "Entry timeout": "진입 주문 시간 초과",
    "Stop invalid on fill": "체결 시 손절가 무효",
    "Entry filled": "진입 체결",
    "Waiting entry fill": "진입 체결 대기",
    "Position missing": "포지션 정보 없음",
    "Stop loss": "손절",
    "TP1 reached": "1차 익절 도달",
    "TP2 reached": "2차 익절 도달",
    "Failed breakout": "돌파 실패",
    "Position managed": "포지션 관리 중",
}


def to_kst(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(KST)


def state_ko(value: str) -> str:
    return STATE_KO.get(value, value)


def action_ko(value: str) -> str:
    return ACTION_KO.get(value, value)


def mode_ko(value: str) -> str:
    return MODE_KO.get(value, value)


def reason_ko(value: str) -> str:
    if value.startswith("Mode="):
        mode = value.replace("Mode=", "")
        return f"모드={mode_ko(mode)}"
    return REASON_KO.get(value, value)
