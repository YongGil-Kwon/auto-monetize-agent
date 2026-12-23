"""Meta Graph API로 인스타그램 캐러셀/릴스 게시물 발행.

캐러셀 플로우: 자식 컨테이너(이미지별, is_carousel_item=true) 생성 → 부모 캐러셀
             컨테이너 생성 → 상태가 FINISHED가 될 때까지 대기 → 발행(media_publish)
릴스 플로우: media_type=REELS + video_url로 컨테이너 생성 → 영상 처리가 끝나
            FINISHED가 될 때까지 대기(이미지보다 훨씬 오래 걸림, 수십 초~수 분) →
            발행(media_publish)
공식 문서: https://developers.facebook.com/docs/instagram-platform/content-publishing/
"""

import time

import requests

import config

GRAPH_BASE = f"https://graph.facebook.com/{config.GRAPH_API_VERSION}"


def _create_child_container(image_url: str) -> str:
    url = f"{GRAPH_BASE}/{config.IG_USER_ID}/media"
    resp = requests.post(
        url,
        data={
            "image_url": image_url,
            "is_carousel_item": "true",
            "access_token": config.IG_ACCESS_TOKEN,
        },
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json()["id"]


def _create_carousel_container(child_ids: list, caption: str) -> str:
    url = f"{GRAPH_BASE}/{config.IG_USER_ID}/media"
    resp = requests.post(
        url,
        data={
            "media_type": "CAROUSEL",
            "caption": caption,
            "children": ",".join(child_ids),
            "access_token": config.IG_ACCESS_TOKEN,
        },
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json()["id"]


def _create_reel_container(video_url: str, caption: str, cover_image_url: str | None = None) -> str:
    url = f"{GRAPH_BASE}/{config.IG_USER_ID}/media"
    data = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
        "access_token": config.IG_ACCESS_TOKEN,
    }
    if cover_image_url:
        data["cover_url"] = cover_image_url
    resp = requests.post(url, data=data, timeout=30)
    resp.raise_for_status()
    return resp.json()["id"]


def _wait_until_finished(container_id: str, timeout_sec: int = 120) -> None:
    url = f"{GRAPH_BASE}/{container_id}"
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        resp = requests.get(
            url, params={"fields": "status_code", "access_token": config.IG_ACCESS_TOKEN}, timeout=15
        )
        resp.raise_for_status()
        status = resp.json().get("status_code")
        if status == "FINISHED":
            return
        if status == "ERROR":
            raise RuntimeError(f"인스타그램 컨테이너 처리 실패: {container_id}")
        time.sleep(3)
    raise TimeoutError(f"인스타그램 컨테이너 처리 타임아웃: {container_id}")


def _publish(container_id: str) -> str:
    url = f"{GRAPH_BASE}/{config.IG_USER_ID}/media_publish"
    resp = requests.post(
        url, data={"creation_id": container_id, "access_token": config.IG_ACCESS_TOKEN}, timeout=20
    )
    resp.raise_for_status()
    return resp.json()["id"]


def publish_carousel(image_urls: list, caption: str) -> str:
    """공개적으로 접근 가능한 image_urls(HTTPS)로 캐러셀을 발행하고 media id를 반환."""
    if not (2 <= len(image_urls) <= 10):
        raise ValueError("인스타그램 캐러셀은 2~10장이어야 합니다.")

    child_ids = [_create_child_container(url) for url in image_urls]
    carousel_id = _create_carousel_container(child_ids, caption)
    _wait_until_finished(carousel_id)
    return _publish(carousel_id)


def publish_reel(video_url: str, caption: str, cover_image_url: str | None = None) -> str:
    """공개적으로 접근 가능한 video_url(HTTPS mp4)로 릴스를 발행하고 media id를 반환.

    영상 처리는 이미지보다 훨씬 오래 걸릴 수 있어(수 분) 타임아웃을 넉넉히 잡는다.
    """
    container_id = _create_reel_container(video_url, caption, cover_image_url)
    _wait_until_finished(container_id, timeout_sec=600)
    return _publish(container_id)
