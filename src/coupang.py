"""쿠팡파트너스 Open API 클라이언트.

문서: https://developers.coupang.com/ (HMAC 서명 방식)
- 서명 대상 문자열: datetime + method + path + query (쿼리스트링은 '?' 제외)
- datetime 포맷: YYMMDDTHHMMSSZ (GMT 기준)
- Authorization 헤더: CEA algorithm=HmacSHA256, access-key={ACCESS_KEY}, signed-date={DATETIME}, signature={SIGNATURE}
"""

import hashlib
import hmac
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests

import config

BASE_URL = "https://api-gateway.coupang.com"
DEEPLINK_PATH = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
PRODUCT_SEARCH_PATH = "/v2/providers/affiliate_open_api/apis/openapi/v1/products/search"


def _signed_date() -> str:
    return datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")


def _signature(method: str, path: str, query: str, signed_date: str) -> str:
    message = f"{signed_date}{method}{path}{query}"
    return hmac.new(
        config.COUPANG_SECRET_KEY.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _auth_header(method: str, full_url: str) -> dict:
    parsed = urlparse(full_url)
    path = parsed.path
    query = parsed.query  # '?' 없이
    signed_date = _signed_date()
    signature = _signature(method, path, query, signed_date)
    authorization = (
        f"CEA algorithm=HmacSHA256, access-key={config.COUPANG_ACCESS_KEY}, "
        f"signed-date={signed_date}, signature={signature}"
    )
    return {"Authorization": authorization, "Content-Type": "application/json;charset=UTF-8"}


def search_products(keyword: str, limit: int = 10) -> list:
    """키워드로 쿠팡 상품을 검색해 리스트로 반환한다."""
    url = f"{BASE_URL}{PRODUCT_SEARCH_PATH}?keyword={keyword}&limit={limit}&subId={config.COUPANG_SUB_ID}"
    headers = _auth_header("GET", url)
    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()
    body = resp.json()
    if body.get("rCode") != "0":
        raise RuntimeError(f"쿠팡 상품 검색 실패: {body}")
    return body.get("data", {}).get("productData", [])


def create_deeplinks(coupang_urls: list) -> dict:
    """일반 쿠팡 상품 URL 목록을 제휴 추적 링크로 변환한다.

    반환값: {original_url: shorten_url}
    """
    url = f"{BASE_URL}{DEEPLINK_PATH}"
    headers = _auth_header("POST", url)
    payload = {"coupangUrls": coupang_urls, "subId": config.COUPANG_SUB_ID}
    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    resp.raise_for_status()
    body = resp.json()
    if body.get("rCode") != "0":
        raise RuntimeError(f"쿠팡 딥링크 생성 실패: {body}")
    return {item["originalUrl"]: item["shortenUrl"] for item in body.get("data", [])}


def get_recommended_products(keyword: str, count: int) -> list:
    """키워드로 상품을 검색하고, 각 상품에 제휴 딥링크를 붙여서 반환한다.

    반환 항목: {"name", "price", "imageUrl", "productUrl", "affiliateUrl"}
    """
    raw_products = search_products(keyword, limit=max(count * 2, 10))
    if not raw_products:
        return []

    selected = raw_products[:count]
    original_urls = [p["productUrl"] for p in selected]
    deeplinks = create_deeplinks(original_urls)

    results = []
    for p in selected:
        results.append(
            {
                "name": p.get("productName", ""),
                "price": p.get("productPrice", 0),
                "imageUrl": p.get("productImage", ""),
                "productUrl": p.get("productUrl", ""),
                "affiliateUrl": deeplinks.get(p.get("productUrl", ""), p.get("productUrl", "")),
            }
        )
    return results
