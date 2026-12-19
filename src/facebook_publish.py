"""Meta Graph API로 동일 콘텐츠를 Facebook 페이지에 크로스포스팅 (대표 이미지 1장 + 캡션)."""

import requests

import config

GRAPH_BASE = f"https://graph.facebook.com/{config.GRAPH_API_VERSION}"


def publish_photo_post(image_url: str, caption: str) -> str:
    url = f"{GRAPH_BASE}/{config.FB_PAGE_ID}/photos"
    resp = requests.post(
        url,
        data={
            "url": image_url,
            "caption": caption,
            "access_token": config.FB_PAGE_ACCESS_TOKEN,
        },
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json().get("post_id", resp.json().get("id"))
