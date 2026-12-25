"""자동 수익화 파이프라인 오케스트레이터.

사용법:
  python3 main.py prepare [--dry-run]   # 니치 선정 → 상품/카피/이미지/링크페이지 생성 (쿠팡 Open API 필요)
  python3 main.py manual --products-file products.json [--niche "니치명"] [--dry-run]
                                         # 쿠팡 Open API 승인 전, 수동으로 고른 상품으로 카드뉴스 콘텐츠 생성
  python3 main.py video --products-file products.json [--niche "니치명"] [--dry-run]
                                         # 같은 상품으로 릴스/쇼츠용 세로 영상(mp4) 생성 (TTS 내레이션 + 배경음악)
  python3 main.py publish [--dry-run]   # prepare/manual이 만든 결과를 인스타/페북에 발행
  python3 main.py run     [--dry-run]   # prepare + publish 한 번에

쿠팡파트너스 Open API 키는 누적 판매금액 15만원을 달성해야 발급 신청이 가능하다.
그 전까지는 'manual' 명령으로, 대시보드에서 직접 만든 상품 링크를 가지고도
캡션/카드뉴스 이미지/링크페이지 생성과 인스타/페북 발행까지 동일하게 쓸 수 있다.
"""

import argparse
import json
from datetime import date
from pathlib import Path

import config
from src import coupang, content_writer, facebook_publish, image_builder, instagram_publish, linkpage, state

MANIFEST_PATH = config.STATE_DIR / "run_today.json"

MOCK_PRICES = [29900, 15900, 9900, 39900]


def build_mock_products(niche: str, count: int) -> list:
    """COUPANG 키가 없을 때, 선정된 니치에 맞춰 콘텐츠 파이프라인만 테스트할 목업 상품 생성."""
    products = []
    for i in range(count):
        n = i + 1
        products.append(
            {
                "name": f"(목업) {niche} 추천템 {n}",
                "price": MOCK_PRICES[i % len(MOCK_PRICES)],
                "imageUrl": f"https://placehold.co/600x600/1c1c1f/f5f5f5.png?text=Mock+{n}",
                "productUrl": f"https://www.coupang.com/vp/products/000000000{n}",
                "affiliateUrl": f"https://coupa.ng/mock{n}",
            }
        )
    return products


REQUIRED_PRODUCT_FIELDS = ("name", "price", "imageUrl", "affiliateUrl")


def _build_and_save(niche: str, products: list, dry_run: bool, mark_used: bool, is_mock: bool = False) -> None:
    """니치+상품 목록으로 캡션/이미지/링크페이지를 만들고 manifest에 저장하는 공통 로직."""
    if not products:
        raise RuntimeError(f"'{niche}'에 대한 상품이 없습니다.")

    content = content_writer.generate_content(niche, products)

    date_str = date.today().isoformat()
    images_dir = (config.OUT_DIR if dry_run else config.DOCS_DIR) / "images" / date_str
    filenames = image_builder.build_slides(content, products, images_dir)

    html = linkpage.build_linkpage(niche, products, date_str)
    linkpage_path = (config.OUT_DIR if dry_run else config.DOCS_DIR) / "index.html"
    linkpage.write_linkpage(html, linkpage_path)

    manifest = {
        "date": date_str,
        "niche": niche,
        "caption": content["full_caption"],
        "content_type": "images",
        "image_filenames": filenames,
        "dry_run_origin": dry_run,
        "is_mock": is_mock,
    }
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    if not dry_run and mark_used:
        state.mark_niche_used(niche)

    print(f"[main] 준비 완료. 이미지 {len(filenames)}장, 링크페이지: {linkpage_path}")
    print(f"[main] 캡션:\n{content['full_caption']}")


def cmd_prepare(dry_run: bool) -> None:
    niche = trend_pick()
    print(f"[main] 오늘의 니치: {niche}")

    is_mock = not (config.COUPANG_ACCESS_KEY and config.COUPANG_SECRET_KEY)
    if is_mock:
        print("[main] COUPANG 키 없음 → 목업 상품으로 콘텐츠 파이프라인만 테스트합니다.")
        print("[main] (목업 콘텐츠는 publish 단계에서 자동으로 발행이 차단됩니다.)")
        products = build_mock_products(niche, config.PRODUCTS_PER_POST)
    else:
        products = coupang.get_recommended_products(niche, config.PRODUCTS_PER_POST)

    _build_and_save(niche, products, dry_run, mark_used=True, is_mock=is_mock)


def _load_manual_products(products_file: str) -> list:
    path = Path(products_file)
    if not path.exists():
        raise RuntimeError(
            f"상품 파일을 찾을 수 없습니다: {products_file}\n"
            "products.json.example을 복사해서 채워넣으세요: cp products.json.example products.json"
        )
    with open(path, "r", encoding="utf-8") as f:
        products = json.load(f)

    if not isinstance(products, list) or not products:
        raise RuntimeError("상품 파일은 비어있지 않은 JSON 배열이어야 합니다.")

    for i, p in enumerate(products):
        missing = [field for field in REQUIRED_PRODUCT_FIELDS if field not in p]
        if missing:
            raise RuntimeError(f"{i + 1}번째 상품에 필수 필드가 없습니다: {missing}")
    return products


def cmd_manual(dry_run: bool, niche: str, products_file: str) -> None:
    products = _load_manual_products(products_file)
    if not niche:
        niche = input("이 콘텐츠의 니치/주제를 입력하세요 (예: 캠핑의자): ").strip()
    if not niche:
        raise RuntimeError("--niche 값이 필요합니다.")

    print(f"[main] 수동 입력 모드. niche: {niche}, 상품 {len(products)}개")
    _build_and_save(niche, products, dry_run, mark_used=False)


def cmd_video(dry_run: bool, niche: str, products_file: str) -> None:
    from src import video_assembler

    products = _load_manual_products(products_file)
    if not niche:
        niche = input("이 영상의 니치/주제를 입력하세요 (예: 캠핑의자): ").strip()
    if not niche:
        raise RuntimeError("--niche 값이 필요합니다.")

    print(f"[main] 릴스/쇼츠 영상 생성. niche: {niche}, 상품 {len(products)}개")
    content = content_writer.generate_content(niche, products)

    date_str = date.today().isoformat()
    out_dir = (config.OUT_DIR if dry_run else config.DOCS_DIR) / "video" / date_str
    video_path = video_assembler.build_video(content, products, out_dir)

    manifest = {
        "date": date_str,
        "niche": niche,
        "caption": content["full_caption"],
        "content_type": "video",
        "video_filename": video_path.name,
        "dry_run_origin": dry_run,
    }
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"[main] 영상 생성 완료: {video_path}")
    print(f"[main] 캡션:\n{content['full_caption']}")


def trend_pick() -> str:
    from src import trend_research

    return trend_research.pick_today_niche()


def cmd_publish(dry_run: bool) -> None:
    if not MANIFEST_PATH.exists():
        raise RuntimeError("실행할 결과가 없습니다. 먼저 'prepare'를 실행하세요.")

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    if dry_run:
        print("[main] --dry-run: 실제 발행 없이 아래 내용만 출력합니다.")
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
        return

    if manifest.get("is_mock"):
        # 2026-12-25 실제 사고: 쿠팡 API 키 없이 cron이 돌면서 목업 상품이 실제
        # 인스타그램 계정에 발행된 적이 있음. 목업 콘텐츠는 절대 실제 발행하지 않음.
        raise RuntimeError(
            "이 콘텐츠는 목업(테스트용) 상품으로 만들어졌습니다 — 실제 발행을 차단합니다.\n"
            "쿠팡 Open API 키를 설정하거나, 'manual'/'video' 명령으로 실제 상품 데이터를 넣어 다시 준비하세요."
        )

    if not config.GITHUB_PAGES_BASE_URL:
        raise RuntimeError("GITHUB_PAGES_BASE_URL이 설정되지 않았습니다 (.env 확인).")

    caption = manifest["caption"]
    content_type = manifest.get("content_type", "images")

    if content_type == "video":
        video_url = f"{config.GITHUB_PAGES_BASE_URL}/video/{manifest['date']}/{manifest['video_filename']}"
        if config.IG_USER_ID and config.IG_ACCESS_TOKEN:
            media_id = instagram_publish.publish_reel(video_url, caption)
            print(f"[main] 인스타그램 릴스 발행 완료: {media_id}")
        else:
            print("[main] IG 키 없음 → 인스타그램 발행 스킵")
        # 페이스북 영상 발행은 아직 미구현 (카드뉴스용 photo 엔드포인트와 다른 플로우 필요)
        return

    image_urls = [
        f"{config.GITHUB_PAGES_BASE_URL}/images/{manifest['date']}/{fname}"
        for fname in manifest["image_filenames"]
    ]

    if config.IG_USER_ID and config.IG_ACCESS_TOKEN:
        media_id = instagram_publish.publish_carousel(image_urls, caption)
        print(f"[main] 인스타그램 발행 완료: {media_id}")
    else:
        print("[main] IG 키 없음 → 인스타그램 발행 스킵")

    if config.FB_PAGE_ID and config.FB_PAGE_ACCESS_TOKEN:
        post_id = facebook_publish.publish_photo_post(image_urls[0], caption)
        print(f"[main] 페이스북 발행 완료: {post_id}")
    else:
        print("[main] FB 키 없음 → 페이스북 발행 스킵")


def main() -> None:
    parser = argparse.ArgumentParser(description="자동 수익화 파이프라인")
    parser.add_argument("command", choices=["prepare", "manual", "video", "publish", "run"])
    parser.add_argument("--dry-run", action="store_true", help="실제 API 호출/발행 없이 로컬 out/ 폴더에만 생성")
    parser.add_argument("--niche", default="", help="manual 명령에서 사용할 니치/주제 (미입력시 프롬프트로 물어봄)")
    parser.add_argument(
        "--products-file",
        default="products.json",
        help="manual 명령에서 읽을 상품 목록 JSON 파일 경로 (기본값: products.json)",
    )
    args = parser.parse_args()

    if args.command == "prepare":
        cmd_prepare(args.dry_run)
    elif args.command == "manual":
        cmd_manual(args.dry_run, args.niche, args.products_file)
    elif args.command == "video":
        cmd_video(args.dry_run, args.niche, args.products_file)
    elif args.command == "run":
        cmd_prepare(args.dry_run)

    if args.command in ("publish", "run"):
        cmd_publish(args.dry_run)


if __name__ == "__main__":
    main()
