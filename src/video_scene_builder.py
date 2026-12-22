"""릴스/쇼츠용 세로(1080x1920) 장면 이미지를 '배경'과 '텍스트 오버레이' 두 장으로 나눠 렌더링.

배경(상품 사진/그라디언트)에는 켄번즈(천천히 확대되는) 모션을 주고, 텍스트 오버레이는
고정된 채로 그 위에 합성한다 — 이렇게 분리해야 모션 중에도 글자가 흔들리거나 번지지
않는다. 실제 합성/모션은 video_assembler.py가 담당하고, 이 모듈은 정적 PNG만 만든다.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from src.image_builder import (
    BG_BOTTOM,
    BG_TOP,
    CARD_BG,
    CORAL,
    CTA_BG_BOTTOM,
    CTA_BG_TOP,
    GOLD,
    SUB_TEXT_COLOR,
    TEXT_COLOR,
    _add_glow,
    _download_image,
    _draw_multiline,
    _font,
    _gradient_background,
    _pill,
)

WIDTH, HEIGHT = 1080, 1920


def _transparent_canvas() -> Image.Image:
    return Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))


def _bg_canvas(top_color=BG_TOP, bottom_color=BG_BOTTOM, glows=True) -> Image.Image:
    img = _gradient_background(top_color, bottom_color, size=(WIDTH, HEIGHT))
    if glows:
        _add_glow(img, (WIDTH * 0.85, HEIGHT * 0.1), 460, CORAL, alpha=70)
        _add_glow(img, (WIDTH * 0.1, HEIGHT * 0.92), 420, GOLD, alpha=55)
    return img


def render_hook_scene(title: str, subtitle: str) -> tuple:
    bg = _bg_canvas()

    overlay = _transparent_canvas()
    draw = ImageDraw.Draw(overlay)
    y = _pill(draw, WIDTH / 2, 150, "오늘의 추천", _font(34, "Bold"), (*CORAL, 255), (*TEXT_COLOR, 255))
    y = _draw_multiline(draw, title, _font(82, "Black"), WIDTH / 2, y + 140, WIDTH - 140, (*TEXT_COLOR, 255), line_gap=14)
    _draw_multiline(draw, subtitle, _font(42, "Medium"), WIDTH / 2, y + 36, WIDTH - 220, (*SUB_TEXT_COLOR, 255))
    return bg, overlay


def render_product_scene(index: int, total: int, name: str, point: str, price: int, image_url: str) -> tuple:
    bg = _bg_canvas()
    bg_draw = ImageDraw.Draw(bg)

    card_box = (110, 170, WIDTH - 110, 1260)
    shadow = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle(
        (card_box[0] + 10, card_box[1] + 26, card_box[2] + 10, card_box[3] + 26), radius=44, fill=(0, 0, 0, 150)
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(28))
    bg_rgba = Image.alpha_composite(bg.convert("RGBA"), shadow)
    bg = bg_rgba.convert("RGB")
    bg_draw = ImageDraw.Draw(bg)
    bg_draw.rounded_rectangle(card_box, radius=44, fill=CARD_BG)

    try:
        product_img = _download_image(image_url)
        inner_w, inner_h = card_box[2] - card_box[0] - 60, card_box[3] - card_box[1] - 60
        product_img.thumbnail((inner_w, inner_h))
        px = card_box[0] + (card_box[2] - card_box[0] - product_img.width) // 2
        py = card_box[1] + (card_box[3] - card_box[1] - product_img.height) // 2
        bg.paste(product_img, (px, py))
    except Exception as exc:
        print(f"[video_scene_builder] 상품 이미지 다운로드 실패({image_url}): {exc}")

    overlay = _transparent_canvas()
    draw = ImageDraw.Draw(overlay)
    _pill(draw, 150 + 14, 70, f"{index} / {total}", _font(32, "Bold"), (*GOLD, 255), (30, 20, 10, 255), pad_x=24, pad_y=12)

    y = 1330
    y = _draw_multiline(draw, name, _font(54, "ExtraBold"), WIDTH / 2, y, WIDTH - 140, (*TEXT_COLOR, 255), line_gap=10)
    y = _draw_multiline(draw, point, _font(36, "Regular"), WIDTH / 2, y + 16, WIDTH - 200, (*SUB_TEXT_COLOR, 255))
    _pill(draw, WIDTH / 2, y + 30, f"{price:,}원~", _font(46, "ExtraBold"), (*CORAL, 255), (*TEXT_COLOR, 255), pad_x=38, pad_y=18)
    return bg, overlay


def render_cta_scene(title: str, subtitle: str) -> tuple:
    bg = _bg_canvas(top_color=CTA_BG_TOP, bottom_color=CTA_BG_BOTTOM, glows=False)
    _add_glow(bg, (WIDTH * 0.2, HEIGHT * 0.12), 400, GOLD, alpha=60)

    overlay = _transparent_canvas()
    draw = ImageDraw.Draw(overlay)
    y = _draw_multiline(draw, title, _font(68, "Black"), WIDTH / 2, 760, WIDTH - 140, (*TEXT_COLOR, 255), line_gap=14)
    _draw_multiline(draw, subtitle, _font(40, "Medium"), WIDTH / 2, y + 30, WIDTH - 200, (255, 235, 238, 255))
    _pill(
        draw, WIDTH / 2, HEIGHT - 420, "★ 프로필 링크 확인하기", _font(42, "ExtraBold"),
        (255, 255, 255, 255), (*CORAL, 255), pad_x=44, pad_y=24,
    )
    return bg, overlay


def save_scene(bg: Image.Image, overlay: Image.Image, out_dir: Path, name: str) -> tuple:
    out_dir.mkdir(parents=True, exist_ok=True)
    bg_path = out_dir / f"{name}_bg.jpg"
    overlay_path = out_dir / f"{name}_overlay.png"
    bg.convert("RGB").save(bg_path, "JPEG", quality=92)
    overlay.save(overlay_path, "PNG")
    return bg_path, overlay_path
