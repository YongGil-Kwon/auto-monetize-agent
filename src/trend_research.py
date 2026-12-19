"""오늘의 니치(쇼핑 키워드)를 수요 데이터로 선정.

Google Trends(pytrends, 무료/키 불필요)로 최근 상승폭이 가장 큰 키워드를 고른다.
pytrends는 비공식 라이브러리라 종종 깨지므로, 실패 시 가장 오래 안 쓴 키워드로
자동 대체(fallback)한다. 운영자의 전문성이 아니라 "오늘 수요가 있는가"만 본다.
"""

import random
import time

import config
from src import state

# 니치 후보 풀. 쿠팡에서 상품 검색이 잘 되는 구체적인 쇼핑 키워드로 구성.
# 자유롭게 추가/삭제 가능.
CANDIDATE_KEYWORDS = [
    "가습기", "공기청정기", "무선청소기", "전기요", "에어프라이어",
    "커피머신", "블루투스이어폰", "캠핑의자", "캠핑랜턴", "휴대용 선풍기",
    "강아지 간식", "고양이 캣타워", "차량용 공기청정기", "홈트레이닝 기구",
    "요가매트", "가성비 노트북 거치대", "미니 냉장고", "전기찜질기",
    "USB 가습기", "수면 안대", "핫팩", "전기난로", "식기세척기 세제",
    "주방 수납용품", "욕실 수납용품", "캠핑 테이블", "보조배터리",
    "무선 충전기", "아이폰 케이스", "에어팟 케이스", "전동 킥보드",
]

# 후보가 많아질수록 Google Trends 요청이 늘어나므로, 하루에 이만큼만 샘플링해서 비교
DAILY_SAMPLE_SIZE = 8


def _trend_growth_score(keyword: str) -> float:
    """최근 3일 평균 / 이전 11일 평균 비율. 클수록 '요즘 뜨는' 키워드."""
    from pytrends.request import TrendReq

    pytrends = TrendReq(hl="ko-KR", tz=540)
    pytrends.build_payload([keyword], timeframe="today 1-m", geo="KR")
    df = pytrends.interest_over_time()
    if df.empty or keyword not in df.columns:
        return 0.0

    series = df[keyword]
    recent = series.tail(3).mean()
    baseline = series.iloc[:-3].mean() if len(series) > 3 else series.mean()
    if baseline <= 0:
        return float(recent)
    return float(recent / baseline)


def pick_today_niche() -> str:
    used_recently = state.recently_used_niches()
    candidates = [k for k in CANDIDATE_KEYWORDS if k not in used_recently]
    if not candidates:
        candidates = CANDIDATE_KEYWORDS[:]

    sample = random.sample(candidates, min(DAILY_SAMPLE_SIZE, len(candidates)))

    scores = {}
    try:
        for keyword in sample:
            scores[keyword] = _trend_growth_score(keyword)
            time.sleep(1.5)  # Google Trends rate limit 회피
    except Exception as exc:  # pytrends는 자주 깨지므로 항상 fallback을 준비
        print(f"[trend_research] pytrends 실패, fallback 사용: {exc}")
        scores = {}

    if scores and max(scores.values()) > 0:
        best = max(scores, key=scores.get)
        print(f"[trend_research] 트렌드 점수: {scores}")
        return best

    fallback = state.least_recently_used(candidates)
    print(f"[trend_research] 트렌드 데이터 없음 → fallback 선택: {fallback}")
    return fallback
