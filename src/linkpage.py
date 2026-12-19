"""인스타그램 bio 링크로 고정해둘 '오늘의 추천 상품' 랜딩 페이지(docs/index.html) 생성.

인스타그램 캡션에는 클릭 가능한 링크를 넣을 수 없어서, bio 링크 하나를 이 페이지로
고정해두고 내용만 매일 갱신하는 방식(흔히 쓰는 link-in-bio 구조).
"""

from pathlib import Path

import config

PAGE_TEMPLATE = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>오늘의 추천 상품</title>
<style>
  body {{ margin:0; padding:24px; background:#121214; color:#f5f5f5;
         font-family:-apple-system,"Noto Sans KR",sans-serif; }}
  h1 {{ font-size:22px; margin-bottom:4px; }}
  p.date {{ color:#aaa; margin-top:0; margin-bottom:24px; }}
  .card {{ display:flex; gap:16px; background:#1c1c1f; border-radius:16px;
           padding:16px; margin-bottom:16px; text-decoration:none; color:inherit; }}
  .card img {{ width:96px; height:96px; object-fit:cover; border-radius:12px; }}
  .card .name {{ font-size:16px; font-weight:600; margin-bottom:6px; }}
  .card .price {{ color:#ffc857; font-weight:700; }}
  .disclosure {{ margin-top:32px; font-size:12px; color:#888; line-height:1.6; }}
</style>
</head>
<body>
  <h1>오늘의 추천 상품</h1>
  <p class="date">{date_str} 업데이트 · 니치: {niche}</p>
  {cards_html}
  <p class="disclosure">{disclosure}</p>
</body>
</html>
"""

CARD_TEMPLATE = """<a class="card" href="{affiliate_url}" target="_blank" rel="noopener sponsored">
  <img src="{image_url}" alt="{name}" />
  <div>
    <div class="name">{name}</div>
    <div class="price">{price:,}원~</div>
  </div>
</a>
"""


def build_linkpage(niche: str, products: list, date_str: str) -> str:
    cards_html = "\n".join(
        CARD_TEMPLATE.format(
            affiliate_url=p["affiliateUrl"],
            image_url=p["imageUrl"],
            name=p["name"],
            price=p["price"],
        )
        for p in products
    )
    return PAGE_TEMPLATE.format(
        date_str=date_str,
        niche=niche,
        cards_html=cards_html,
        disclosure=config.AFFILIATE_DISCLOSURE,
    )


def write_linkpage(html: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
