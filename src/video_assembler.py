"""릴스/쇼츠용 세로 영상(mp4)을 조립.

장면별로 배경(켄번즈 줌 모션) + 고정 텍스트 오버레이를 합성하고, 각 장면에 AI
내레이션(edge-tts) 오디오를 붙인 뒤, 전체 길이에 맞춘 배경음악을 낮은 볼륨으로
깔아 믹스한다.
"""

from pathlib import Path

from moviepy import (
    AudioFileClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    afx,
    concatenate_videoclips,
)

from src import music, narration, video_scene_builder as vsb

WIDTH, HEIGHT = vsb.WIDTH, vsb.HEIGHT
ZOOM_AMOUNT = 0.08  # 장면 동안 8% 확대
MIN_SCENE_DURATION = 2.0
SCENE_PADDING = 0.35  # 내레이션 길이에 더해줄 여유(시작/끝 숨 고르기). 30초 내외를 맞추기 위해 짧게.
BGM_VOLUME = 0.14
NARRATION_RATE = "-10%"  # 기본 속도보다 살짝 느리게 -> 또박또박하고 덜 기계적으로 들림


def _scene_narration_text(slide: dict, product: dict | None) -> str:
    narration = slide.get("narration", "").strip()
    if narration:
        return narration
    # narration 필드가 없을 때를 대비한 안전망 (예전 콘텐츠와의 호환)
    if slide["type"] == "product" and product:
        return slide.get("point", "") or product["name"]
    return slide.get("title", "") or slide.get("subtitle", "")


def _build_scene_clip(bg_path: Path, overlay_path: Path, audio_path: Path) -> "CompositeVideoClip":
    narration_audio = AudioFileClip(str(audio_path)).with_effects(
        [afx.AudioFadeIn(0.08), afx.AudioFadeOut(0.08)]
    )
    duration = max(narration_audio.duration + SCENE_PADDING, MIN_SCENE_DURATION)

    bg_clip = (
        ImageClip(str(bg_path))
        .with_duration(duration)
        .resized(new_size=lambda t: 1 + ZOOM_AMOUNT * (t / duration))
        .with_position("center")
    )
    overlay_clip = ImageClip(str(overlay_path)).with_duration(duration).with_position("center")

    scene = CompositeVideoClip([bg_clip, overlay_clip], size=(WIDTH, HEIGHT)).with_duration(duration)
    scene = scene.with_audio(narration_audio)
    return scene


def build_video(content: dict, products: list, out_dir: Path, voice: str = narration.DEFAULT_VOICE) -> Path:
    """content_writer.generate_content() 결과와 상품 목록으로 릴스/쇼츠용 mp4를 만든다.

    반환값: 생성된 mp4 파일 경로
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes_dir = out_dir / "_scenes"

    clips = []
    product_idx = 0
    total_products = len(products)

    for i, slide in enumerate(content["slides"]):
        slide_type = slide.get("type")
        product = None

        if slide_type == "hook":
            bg, overlay = vsb.render_hook_scene(slide.get("title", ""), slide.get("subtitle", ""))
        elif slide_type == "product":
            product = products[product_idx]
            bg, overlay = vsb.render_product_scene(
                index=product_idx + 1,
                total=total_products,
                name=product["name"],
                point=slide.get("point", ""),
                price=product["price"],
                image_url=product["imageUrl"],
            )
            product_idx += 1
        else:
            bg, overlay = vsb.render_cta_scene(slide.get("title", ""), slide.get("subtitle", ""))

        bg_path, overlay_path = vsb.save_scene(bg, overlay, scenes_dir, f"scene_{i + 1}")

        narration_text = _scene_narration_text(slide, product)
        audio_path = scenes_dir / f"scene_{i + 1}_narration.mp3"
        narration.synthesize(narration_text, audio_path, voice=voice, rate=NARRATION_RATE)

        clips.append(_build_scene_clip(bg_path, overlay_path, audio_path))

    final = concatenate_videoclips(clips, method="compose")

    bgm_path = music.get_background_track_path(final.duration)
    bgm = (
        AudioFileClip(str(bgm_path))
        .with_effects([afx.AudioLoop(duration=final.duration), afx.MultiplyVolume(BGM_VOLUME)])
    )
    mixed_audio = CompositeAudioClip([final.audio, bgm])
    final = final.with_audio(mixed_audio)

    out_path = out_dir / "reel.mp4"
    final.write_videofile(str(out_path), fps=30, codec="libx264", audio_codec="aac", logger=None)
    return out_path
