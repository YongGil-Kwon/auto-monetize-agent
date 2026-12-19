"""자동 수익화 파이프라인 오케스트레이터.

사용법:
  python3 main.py prepare [--dry-run]   # 니치 선정 → 상품/카피/이미지/링크페이지 생성
  python3 main.py publish [--dry-run]   # prepare가 만든 결과를 인스타/페북에 발행
  python3 main.py run     [--dry-run]   # prepare + publish 한 번에
"""

import argparse
import json
from datetime import date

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


def cmd_prepare(dry_run: bool) -> None:
    niche = trend_pick()
    print(f"[main] 오늘의 니치: {niche}")

    if config.COUPANG_ACCESS_KEY and config.COUPANG_SECRET_KEY:
        products = coupang.get_recommended_products(niche, config.PRODUCTS_PER_POST)
    else:
        print("[main] COUPANG 키 없음 → 목업 상품으로 콘텐츠 파이프라인만 테스트합니다.")
        products = build_mock_products(niche, config.PRODUCTS_PER_POST)

    if not products:
        raise RuntimeError(f"'{niche}' 키워드로 상품을 찾지 못했습니다.")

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
        "image_filenames": filenames,
        "dry_run_origin": dry_run,
    }
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    if not dry_run:
        state.mark_niche_used(niche)

    print(f"[main] 준비 완료. 이미지 {len(filenames)}장, 링크페이지: {linkpage_path}")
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

    if not config.GITHUB_PAGES_BASE_URL:
        raise RuntimeError("GITHUB_PAGES_BASE_URL이 설정되지 않았습니다 (.env 확인).")

    image_urls = [
        f"{config.GITHUB_PAGES_BASE_URL}/images/{manifest['date']}/{fname}"
        for fname in manifest["image_filenames"]
    ]
    caption = manifest["caption"]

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
    parser.add_argument("command", choices=["prepare", "publish", "run"])
    parser.add_argument("--dry-run", action="store_true", help="실제 API 호출/발행 없이 로컬 out/ 폴더에만 생성")
    args = parser.parse_args()

    if args.command in ("prepare", "run"):
        cmd_prepare(args.dry_run)
    if args.command in ("publish", "run"):
        cmd_publish(args.dry_run)


if __name__ == "__main__":
    main()
