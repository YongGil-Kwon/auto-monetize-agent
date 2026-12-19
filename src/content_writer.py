"""Claude API로 카드뉴스 슬라이드 문구, 캡션, 해시태그를 생성."""

import json
import re

from anthropic import Anthropic

import config

_client = None


def _get_client() -> Anthropic:
    global _client
    if _client is None:
        _client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _client


PROMPT_TEMPLATE = """너는 한국어 인스타그램 제휴 마케팅 카드뉴스 카피라이터야.
아래 상품 목록을 소개하는 카드뉴스 콘텐츠를 만들어줘.

니치 키워드: {niche}

상품 목록(JSON):
{products_json}

요구사항:
- 슬라이드는 총 {slide_count}장: 1번은 훅(hook) 슬라이드, 2번부터 상품별 슬라이드 1장씩, 마지막은 CTA(행동 유도) 슬라이드.
- 상품 슬라이드의 "point"는 상품명을 반복하지 말고, 왜 좋은지 한 줄 포인트만 써줘(가격도 언급하지 마, 가격은 별도로 표시돼). 과장 광고 문구("최고", "국내 1위" 등 근거 없는 단정)는 쓰지 마.
- 캡션(인스타그램 본문)은 친근한 존댓말로, 이모지 적당히 섞어서 3~5문장.
- 해시태그는 10~15개, 니치와 관련된 한국어 해시태그 위주로.
- 반드시 아래 JSON 형식으로만 응답해. 다른 설명이나 마크다운은 쓰지 마. product 슬라이드에는 title을 넣지 마(상품명은 이미 정해져 있어서 그대로 사용돼).

{{
  "slides": [
    {{"type": "hook", "title": "...", "subtitle": "..."}},
    {{"type": "product", "point": "..."}},
    ...
    {{"type": "cta", "title": "...", "subtitle": "..."}}
  ],
  "caption": "...",
  "hashtags": ["#...", "#..."]
}}
"""


def _extract_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError(f"Claude 응답에서 JSON을 찾지 못했습니다: {text[:300]}")
    return json.loads(match.group(0))


def generate_content(niche: str, products: list) -> dict:
    products_for_prompt = [
        {"name": p["name"], "price": p["price"]} for p in products
    ]
    prompt = PROMPT_TEMPLATE.format(
        niche=niche,
        products_json=json.dumps(products_for_prompt, ensure_ascii=False, indent=2),
        slide_count=len(products) + 2,
    )

    client = _get_client()
    response = client.messages.create(
        model=config.CLAUDE_MODEL,
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    content = _extract_json(text)

    caption = content.get("caption", "").strip()
    hashtags = " ".join(content.get("hashtags", []))
    full_caption = (
        f"{caption}\n\n{config.AFFILIATE_DISCLOSURE}\n"
        f"🔗 상품 링크는 프로필 링크에서 확인하세요!\n\n{hashtags}"
    )
    content["full_caption"] = full_caption
    return content
