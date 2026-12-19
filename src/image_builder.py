"""Pillow로 인스타그램 카드뉴스(1080x1350) 이미지를 생성."""

import io
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

import config

WIDTH, HEIGHT = 1080, 1350
BG_COLOR = (18, 18, 20)
ACCENT_COLOR = (255, 200, 87)
TEXT_COLOR = (245, 245, 245)
SUB_TEXT_COLOR = (200, 200, 200)

FONT_PATH = config.ASSETS_DIR / "fonts" / "NotoSansKR-Variable.ttf"


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_PATH), size)


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list:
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


def _base_canvas() -> Image.Image:
    return Image.new("RGB", (WIDTH, HEIGHT), BG_COLOR)


def _download_image(url: str) -> Image.Image:
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    return Image.open(io.BytesIO(resp.content)).convert("RGB")


def build_hook_slide(title: str, subtitle: str) -> Image.Image:
    img = _base_canvas()
    draw = ImageDraw.Draw(img)
    draw.rectangle([(0, 0), (WIDTH, 16)], fill=ACCENT_COLOR)
    y = _draw_multiline(draw, title, _font(72), WIDTH / 2, 480, WIDTH - 160, TEXT_COLOR)
    _draw_multiline(draw, subtitle, _font(38), WIDTH / 2, y + 30, WIDTH - 220, SUB_TEXT_COLOR)
    return img


def build_product_slide(index: int, total: int, name: str, point: str, price: int, image_url: str) -> Image.Image:
    img = _base_canvas()
    draw = ImageDraw.Draw(img)

    try:
        product_img = _download_image(image_url)
        product_img.thumbnail((760, 620))
        px = (WIDTH - product_img.width) // 2
        img.paste(product_img, (px, 90))
    except Exception as exc:
        print(f"[image_builder] 상품 이미지 다운로드 실패({image_url}): {exc}")

    draw.text((60, 40), f"{index}/{total}", font=_font(32), fill=ACCENT_COLOR)

    y = 760
    y = _draw_multiline(draw, name, _font(46), WIDTH / 2, y, WIDTH - 160, TEXT_COLOR)
    y = _draw_multiline(draw, point, _font(32), WIDTH / 2, y + 16, WIDTH - 200, SUB_TEXT_COLOR)

    price_text = f"{price:,}원~"
    bbox = draw.textbbox((0, 0), price_text, font=_font(44))
    w = bbox[2] - bbox[0]
    draw.text((WIDTH / 2 - w / 2, y + 30), price_text, font=_font(44), fill=ACCENT_COLOR)
    return img


def build_cta_slide(title: str, subtitle: str) -> Image.Image:
    img = _base_canvas()
    draw = ImageDraw.Draw(img)
    draw.rectangle([(0, HEIGHT - 16), (WIDTH, HEIGHT)], fill=ACCENT_COLOR)
    y = _draw_multiline(draw, title, _font(60), WIDTH / 2, 500, WIDTH - 160, TEXT_COLOR)
    _draw_multiline(draw, subtitle, _font(36), WIDTH / 2, y + 30, WIDTH - 200, SUB_TEXT_COLOR)
    _draw_multiline(draw, "👆 프로필 링크를 확인하세요", _font(34), WIDTH / 2, HEIGHT - 160, WIDTH - 200, ACCENT_COLOR)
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
                name=slide.get("title", product["name"]),
                point=slide.get("point", ""),
                price=product["price"],
                image_url=product["imageUrl"],
            )
            product_idx += 1
        else:  # cta
            img = build_cta_slide(slide.get("title", ""), slide.get("subtitle", ""))

        filename = f"slide_{i + 1}.jpg"
        img.save(out_dir / filename, "JPEG", quality=90)
        filenames.append(filename)

    return filenames
