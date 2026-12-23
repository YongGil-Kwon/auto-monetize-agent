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
- hook 슬라이드의 "title"은 스크롤을 멈추게 할 만큼 강한 한 문장(질문형이나 공감형, 예: "OOO 때문에 고민이었다면?")으로 쓰고, "subtitle"에는 이 카드뉴스에서 뭘 얻을 수 있는지(예: "OO개 추천템 비교" 같은 안내)를 써줘.
- 상품 슬라이드의 "point"는 상품명을 반복하지 말고, "이런 상황/이런 사람에게 좋다"는 구체적인 상황 설명 1~2줄로 써줘(가격은 언급하지 마, 별도로 표시됨). 과장 광고 문구("최고", "국내 1위", "필수템" 등 근거 없는 단정)는 쓰지 마.
- cta 슬라이드의 "subtitle"에는 다음 행동을 구체적으로 안내해줘(예: "프로필 링크에서 가격 비교하고 고르기").
- 각 슬라이드에는 "narration" 필드도 추가해줘. 이건 릴스/쇼츠 영상에서 AI 음성이
  소리 내어 읽을 대사야. **절대로 title/point를 그대로 읽는 문장이 아니라, 완전히
  따로 쓴 짧고 자연스러운 구어체 한 문장(8~16음절 정도, 영상 전체가 30초 안팎이
  되도록 꼭 짧게)**으로 써줘. 사람이 친구한테 빠르게 추천하듯 캐주얼하게, 상품의
  정식 명칭이나 스펙(숫자, 용량, 개수 등)을 그대로 읽지 말고 핵심 느낌만 캐주얼하게
  전달해. 문장 끝에 "?", "!", "..." 같은 걸 자연스럽게 써서 리듬감을 줘도 좋아.
  예시 스타일: hook는 "이거 몰랐으면 손해일 수도?", product는 "이건 진짜 가성비
  미쳤더라", cta는 "자세한 건 프로필에서 바로 확인해!" 같은 톤.
- 캡션(인스타그램 본문)은 아래 구조를 반드시 지켜서 써줘, 친근한 존댓말, 문장 사이 줄바꿈 활용:
  1) 스크롤을 멈추게 할 공감형 훅 문장 1줄
  2) 이 상품들을 왜 모았는지, 어떤 기준으로 골랐는지 설명하는 2~3문장
  3) "👉 스와이프해서 {product_count}가지 추천템 다 보고 가세요!" 같은 명확한 탐색 안내 1줄
  (가격/링크 안내는 이미 자동으로 뒤에 붙으니 쓰지 마)
- 해시태그는 10~15개, 니치와 관련된 한국어 해시태그 위주로.
- 반드시 아래 JSON 형식으로만 응답해. 다른 설명이나 마크다운은 쓰지 마. product 슬라이드에는 title을 넣지 마(상품명은 이미 정해져 있어서 그대로 사용돼).

{{
  "slides": [
    {{"type": "hook", "title": "...", "subtitle": "...", "narration": "..."}},
    {{"type": "product", "point": "...", "narration": "..."}},
    ...
    {{"type": "cta", "title": "...", "subtitle": "...", "narration": "..."}}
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
        product_count=len(products),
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
        f"{caption}\n\n"
        f"💬 어떤 게 제일 끌리세요? 댓글로 알려주세요!\n"
        f"🔗 상품 링크·가격은 프로필 링크에서 바로 확인하실 수 있어요\n\n"
        f"{config.AFFILIATE_DISCLOSURE}\n\n{hashtags}"
    )
    content["full_caption"] = full_caption
    return content
