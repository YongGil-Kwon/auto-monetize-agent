"""`.env`에 넣은 Meta(Instagram/Facebook) 자격증명이 실제로 동작하는지 가볍게 점검.

실제 게시물을 올리지 않고, 읽기 전용 API 호출로만 확인한다.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

import config


def check_instagram() -> bool:
    if not (config.IG_USER_ID and config.IG_ACCESS_TOKEN):
        print("[IG] IG_USER_ID / IG_ACCESS_TOKEN이 .env에 없습니다. 스킵.")
        return False
    url = f"https://graph.facebook.com/{config.GRAPH_API_VERSION}/{config.IG_USER_ID}"
    resp = requests.get(url, params={"fields": "username,account_type", "access_token": config.IG_ACCESS_TOKEN}, timeout=15)
    if resp.status_code != 200:
        print(f"[IG] 실패 ({resp.status_code}): {resp.text}")
        return False
    data = resp.json()
    print(f"[IG] 연결 확인: @{data.get('username')} (account_type={data.get('account_type')})")
    return True


def check_facebook() -> bool:
    if not (config.FB_PAGE_ID and config.FB_PAGE_ACCESS_TOKEN):
        print("[FB] FB_PAGE_ID / FB_PAGE_ACCESS_TOKEN이 .env에 없습니다. 스킵.")
        return False
    url = f"https://graph.facebook.com/{config.GRAPH_API_VERSION}/{config.FB_PAGE_ID}"
    resp = requests.get(url, params={"fields": "name", "access_token": config.FB_PAGE_ACCESS_TOKEN}, timeout=15)
    if resp.status_code != 200:
        print(f"[FB] 실패 ({resp.status_code}): {resp.text}")
        return False
    data = resp.json()
    print(f"[FB] 연결 확인: {data.get('name')} 페이지")
    return True


def main() -> None:
    ig_ok = check_instagram()
    fb_ok = check_facebook()
    if not (ig_ok or fb_ok):
        print("\n둘 다 확인하지 못했습니다. scripts/get_meta_tokens.py로 먼저 토큰을 발급하세요.")
        sys.exit(1)


if __name__ == "__main__":
    main()
