import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent
STATE_DIR = ROOT_DIR / "state"
DOCS_DIR = ROOT_DIR / "docs"
OUT_DIR = ROOT_DIR / "out"
ASSETS_DIR = ROOT_DIR / "assets"

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-haiku-4-5-20251001")

COUPANG_ACCESS_KEY = os.getenv("COUPANG_ACCESS_KEY", "")
COUPANG_SECRET_KEY = os.getenv("COUPANG_SECRET_KEY", "")
COUPANG_SUB_ID = os.getenv("COUPANG_SUB_ID", "ig-main")

IG_USER_ID = os.getenv("IG_USER_ID", "")
IG_ACCESS_TOKEN = os.getenv("IG_ACCESS_TOKEN", "")
GRAPH_API_VERSION = os.getenv("GRAPH_API_VERSION", "v27.0")

FB_PAGE_ID = os.getenv("FB_PAGE_ID", "")
FB_PAGE_ACCESS_TOKEN = os.getenv("FB_PAGE_ACCESS_TOKEN", "")

GITHUB_PAGES_BASE_URL = os.getenv("GITHUB_PAGES_BASE_URL", "").rstrip("/")

PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "")

# 한 번 다룬 니치 키워드는 이 기간(일) 동안 다시 고르지 않음
NICHE_COOLDOWN_DAYS = 14

# 카드뉴스에 소개할 상품 수
PRODUCTS_PER_POST = 4

# 공정거래위원회 가이드라인에 따른 제휴 마케팅 표시 문구 (임의 삭제 금지)
AFFILIATE_DISCLOSURE = (
    "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
)
