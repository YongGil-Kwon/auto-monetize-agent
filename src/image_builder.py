"""Pillow로 인스타그램 카드뉴스(1080x1350) 이미지를 생성.

밋밋해 보이지 않도록: 그라디언트 배경 + 흐린 컬러 글로우, 변동폭 폰트의 Black/ExtraBold
굵기, 필(pill) 배지, 그림자가 있는 카드형 상품 이미지 프레임을 사용한다.
"""

import io
from pathlib import Path

import requests
from fontTools.ttLib import TTFont as _TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

import config

WIDTH, HEIGHT = 1080, 1350

# 다크 인디고 -> 블랙 그라디언트 배경 + 코럴/골드 포인트 컬러
BG_TOP = (36, 20, 64)
BG_BOTTOM = (10, 9, 16)
CTA_BG_TOP = (255, 77, 109)
CTA_BG_BOTTOM = (43, 11, 63)

CORAL = (255, 77, 109)
GOLD = (255, 200, 87)
TEXT_COLOR = (250, 250, 252)
SUB_TEXT_COLOR = (214, 210, 224)
CARD_BG = (247, 245, 250)

FONT_PATH = config.ASSETS_DIR / "fonts" / "NotoSansKR-Variable.ttf"


def _font(size: int, weight: str = "Regular") -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(FONT_PATH), size)
    try:
        font.set_variation_by_name(weight)
    except Exception:
        pass
    return font


_FONT_CMAP = None


def _supported_chars(text: str) -> str:
    """폰트에 없는 글리프(이모지/픽토그램 등)는 네모 박스로 깨지므로 제거.

    Noto Sans KR은 화살표(→)나 별표(★) 같은 기호는 포함하지만, 사람 모양
    이모지(👉, 🏕 등)는 포함하지 않는다. Claude가 생성한 텍스트에 이런 이모지가
    섞여 있어도 안전하게 걸러내도록, 실제 폰트의 글리프 목록을 기준으로 필터링한다.
    """
    global _FONT_CMAP
    if _FONT_CMAP is None:
        _FONT_CMAP = _TTFont(str(FONT_PATH)).getBestCmap()
    return "".join(ch for ch in text if ch in ("\n",) or ord(ch) in _FONT_CMAP or ch == " ")


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list:
    text = _supported_chars(text)
    words = text.split(" ")
    lines, current = [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        if draw.textbbox((0, 0), trial, font=font)[2] <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _draw_multiline(draw, text, font, center_x, start_y, max_width, fill, line_gap=14):
    lines = _wrap_text(draw, text, font, max_width)
    y = start_y
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        draw.text((center_x - w / 2, y), line, font=font, fill=fill)
        y += h + line_gap
    return y


def _gradient_background(top_color, bottom_color, size=(WIDTH, HEIGHT)) -> Image.Image:
    gradient = Image.linear_gradient("L").resize(size)
    return ImageOps.colorize(gradient, black=top_color, white=bottom_color).convert("RGB")


def _add_glow(img: Image.Image, center, radius, color, alpha=90) -> None:
    """부드럽게 번지는 컬러 글로우 블롭을 배경에 더해 깊이감을 준다."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    x, y = center
    draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=(*color, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(radius // 2))
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"), (0, 0))


def _pill(draw, center_x, y, text, font, bg_color, text_color, pad_x=28, pad_y=14):
    """가운데 정렬된 캡슐(필) 배지를 그리고, 다음에 그릴 y좌표를 반환."""
    bbox = draw.textbbox((0, 0), text, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    box = [center_x - w / 2 - pad_x, y, center_x + w / 2 + pad_x, y + h + pad_y * 2]
    draw.rounded_rectangle(box, radius=(box[3] - box[1]) / 2, fill=bg_color)
    draw.text((center_x - w / 2, y + pad_y - bbox[1]), text, font=font, fill=text_color)
    return box[3]


def _base_canvas(top_color=BG_TOP, bottom_color=BG_BOTTOM, glows=True) -> Image.Image:
    img = _gradient_background(top_color, bottom_color)
    if glows:
        _add_glow(img, (WIDTH * 0.85, HEIGHT * 0.12), 420, CORAL, alpha=70)
        _add_glow(img, (WIDTH * 0.1, HEIGHT * 0.9), 380, GOLD, alpha=55)
    return img


def _download_image(url: str) -> Image.Image:
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    return Image.open(io.BytesIO(resp.content)).convert("RGB")


def build_hook_slide(title: str, subtitle: str) -> Image.Image:
    img = _base_canvas()
    draw = ImageDraw.Draw(img)

    y = _pill(draw, WIDTH / 2, 110, "오늘의 추천", _font(30, "Bold"), CORAL, TEXT_COLOR)
    y = _draw_multiline(draw, title, _font(76, "Black"), WIDTH / 2, y + 90, WIDTH - 140, TEXT_COLOR, line_gap=10)
    _draw_multiline(draw, subtitle, _font(38, "Medium"), WIDTH / 2, y + 26, WIDTH - 220, SUB_TEXT_COLOR)

    _pill(draw, WIDTH / 2, HEIGHT - 170, "→ 스와이프해서 확인하세요", _font(32, "SemiBold"), GOLD, (30, 20, 10))
    return img


def build_product_slide(index: int, total: int, name: str, point: str, price: int, image_url: str) -> Image.Image:
    img = _base_canvas()
    draw = ImageDraw.Draw(img)

    # 상품 이미지를 그림자 있는 흰색 카드 프레임 안에
    card_box = (140, 90, WIDTH - 140, 680)
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle(
        (card_box[0] + 10, card_box[1] + 22, card_box[2] + 10, card_box[3] + 22), radius=36, fill=(0, 0, 0, 140)
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(24))
    img.paste(Image.alpha_composite(img.convert("RGBA"), shadow).convert("RGB"), (0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(card_box, radius=36, fill=CARD_BG)

    try:
        product_img = _download_image(image_url)
        inner_w, inner_h = card_box[2] - card_box[0] - 48, card_box[3] - card_box[1] - 48
        product_img.thumbnail((inner_w, inner_h))
        px = card_box[0] + (card_box[2] - card_box[0] - product_img.width) // 2
        py = card_box[1] + (card_box[3] - card_box[1] - product_img.height) // 2
        img.paste(product_img, (px, py))
        draw = ImageDraw.Draw(img)
    except Exception as exc:
        print(f"[image_builder] 상품 이미지 다운로드 실패({image_url}): {exc}")

    _pill(draw, 150 + 10, 40, f"{index} / {total}", _font(28, "Bold"), GOLD, (30, 20, 10), pad_x=22, pad_y=10)

    y = 740
    y = _draw_multiline(draw, name, _font(48, "ExtraBold"), WIDTH / 2, y, WIDTH - 160, TEXT_COLOR, line_gap=8)
    y = _draw_multiline(draw, point, _font(32, "Regular"), WIDTH / 2, y + 14, WIDTH - 200, SUB_TEXT_COLOR)

    _pill(draw, WIDTH / 2, y + 26, f"{price:,}원~", _font(42, "ExtraBold"), CORAL, TEXT_COLOR, pad_x=36, pad_y=16)
    return img


def build_cta_slide(title: str, subtitle: str) -> Image.Image:
    img = _base_canvas(top_color=CTA_BG_TOP, bottom_color=CTA_BG_BOTTOM, glows=False)
    draw = ImageDraw.Draw(img)
    _add_glow(img, (WIDTH * 0.2, HEIGHT * 0.15), 360, GOLD, alpha=60)
    draw = ImageDraw.Draw(img)

    y = _draw_multiline(draw, title, _font(62, "Black"), WIDTH / 2, 460, WIDTH - 140, TEXT_COLOR, line_gap=10)
    _draw_multiline(draw, subtitle, _font(36, "Medium"), WIDTH / 2, y + 26, WIDTH - 200, (255, 235, 238))

    _pill(draw, WIDTH / 2, HEIGHT - 220, "★ 프로필 링크 확인하기", _font(38, "ExtraBold"), (255, 255, 255), CORAL, pad_x=40, pad_y=22)
    return img


def build_slides(content: dict, products: list, out_dir: Path) -> list:
    """content_writer.generate_content() 결과와 상품 목록으로 슬라이드 이미지들을 생성해 저장.

    반환값: 생성된 이미지 파일명 리스트 (out_dir 기준 상대경로)
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    filenames = []
    product_idx = 0
    total_products = len(products)

    for i, slide in enumerate(content["slides"]):
        slide_type = slide.get("type")
        if slide_type == "hook":
            img = build_hook_slide(slide.get("title", ""), slide.get("subtitle", ""))
        elif slide_type == "product":
            product = products[product_idx]
            img = build_product_slide(
                index=product_idx + 1,
                total=total_products,
                name=product["name"],
                point=slide.get("point", ""),
                price=product["price"],
                image_url=product["imageUrl"],
            )
            product_idx += 1
        else:  # cta
            img = build_cta_slide(slide.get("title", ""), slide.get("subtitle", ""))

        filename = f"slide_{i + 1}.jpg"
        img.save(out_dir / filename, "JPEG", quality=92)
        filenames.append(filename)

    return filenames
