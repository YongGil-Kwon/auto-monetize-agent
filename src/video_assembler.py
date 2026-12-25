"""릴스/쇼츠용 세로 영상(mp4)을 조립.

장면별로 배경(켄번즈 줌/팬 모션) + 고정 텍스트 오버레이를 합성하고, 각 장면에 AI
내레이션(edge-tts) 오디오를 붙인 뒤, 장면과 장면 사이는 짧게 크로스페이드로
이어 붙인다. 마지막에 전체 길이에 맞춘 배경음악을 낮은 볼륨으로 깔아 믹스하고,
영상 맨 처음/끝에는 검은 화면에서 페이드 인/아웃을 준다.
"""

import shutil
from pathlib import Path

from moviepy import (
    AudioFileClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    afx,
    concatenate_videoclips,
    vfx,
)

from src import music, narration, video_scene_builder as vsb

WIDTH, HEIGHT = vsb.WIDTH, vsb.HEIGHT
ZOOM_AMOUNT = 0.08  # 장면 동안 8% 확대(또는 축소) — 팬 여백 계산의 기준값이기도 함
MIN_SCENE_DURATION = 3.2  # 편집자 검수 피드백: 12초짜리 초안이 "읽기 전에 넘어간다"는
                          # 지적이 있어, 장면당 최소 노출 시간을 2.0 -> 3.2초로 늘림.
SCENE_PADDING = 0.6  # 내레이션 길이에 더해줄 여유(시작/끝 숨 고르기). 0.35 -> 0.6초로 늘려
                     # 텍스트를 읽을 시간을 좀 더 확보.
BGM_VOLUME = 0.14

# edge-tts의 rate는 해당 음성의 "기본 속도" 대비 증감률(%)이다. 기존 "-10%"는
#또박또박하지만 너무 느리다는 피드백이 있어, 기본보다 살짝 빠르게 조정했다.
# 체감상 +5%~+12% 구간이 "빠릿하지만 아직 자연스러운" 느낌이고, +15%를 넘어가면
# 기계적으로 들리기 시작한다. 더 빠르게/느리게 튜닝하고 싶으면 이 값만 바꾸면 된다.
# (실제 mp3를 몇 개 렌더링해서 귀로 확인하고 미세조정하는 것을 권장)
# 품질 개선 2차: +8% -> +4%로 살짝 늦춰 발음이 더 또렷하게 들리도록 조정.
NARRATION_RATE = "+4%"

# 장면 전환 시 겹치는 시간(초). SCENE_PADDING보다 짧아야 한다 — 각 장면은
# 내레이션이 끝난 뒤 SCENE_PADDING만큼 "무음 꼬리"를 가지고 있어서, 전환 겹침이
# 그 무음 구간 안에서만 일어나면 서로 다른 장면의 내레이션이 겹쳐 들리지 않는다.
CROSSFADE_DURATION = 0.28

# 영상 전체의 시작/끝에 주는 블랙 페이드(영상+오디오 모두)
INTRO_OUTRO_FADE = 0.35

# 1080x1920 @30fps 숏폼 기준 고화질/용량 균형점. 인스타/유튜브/틱톡 모두 업로드 시
# 자체적으로 재압축하므로 이보다 훨씬 높일 필요는 없음. 20~30초 클립이면 대략
# 20~35MB 선에서 나오는 게 정상.
VIDEO_BITRATE = "8000k"
AUDIO_BITRATE = "192k"


def _scene_narration_text(slide: dict, product: dict | None) -> str:
    narration = slide.get("narration", "").strip()
    if narration:
        return narration
    # narration 필드가 없을 때를 대비한 안전망 (예전 콘텐츠와의 호환)
    if slide["type"] == "product" and product:
        return slide.get("point", "") or product["name"]
    return slide.get("title", "") or slide.get("subtitle", "")


def _motion_profile(scene_index: int, duration: float):
    """장면마다 다른 카메라 움직임(줌인/줌아웃 + 대각선/수직 팬)을 반환한다.

    모든 장면이 "중앙으로 줌인"만 반복하면 단조롭게 느껴지므로 4가지 패턴을
    순환시킨다. 팬 이동량은 항상 그 시점의 줌 배율이 만들어주는 여백(margin)
    비율 안에서만 움직이도록 설계해서, 확대된 이미지의 가장자리가 캔버스 밖으로
    빠져 빈 공간이 노출되는 일이 없다 (scale과 팬이 같은 0→1 진행도로 움직이기
    때문에 비율이 항상 일정하게 유지됨).

    반환값: (scale_fn, position_fn) — 둘 다 t(초)를 받는 함수.
    """
    variant = scene_index % 4
    is_zoom_out = variant == 1

    def zoom_in(t):
        return 1 + ZOOM_AMOUNT * (t / duration)

    def zoom_out(t):
        return 1 + ZOOM_AMOUNT * (1 - t / duration)

    scale_fn = zoom_out if is_zoom_out else zoom_in

    if variant == 0:
        pan_x, pan_y = 26, 42  # 줌인하며 우하단으로 살짝 팬
    elif variant == 1:
        pan_x, pan_y = 0, 0  # 풀백(축소)은 팬 없이 담백하게 — 변화를 주는 용도
    elif variant == 2:
        pan_x, pan_y = -26, -42  # 줌인하며 좌상단으로 살짝 팬 (0번과 반대 방향)
    else:
        pan_x, pan_y = 0, -48  # 줌인하며 위로만 살짝 팬 (수직 이동)

    def progress(t):
        return (1 - t / duration) if is_zoom_out else (t / duration)

    def position_fn(t):
        s = scale_fn(t)
        p = progress(t)
        w, h = WIDTH * s, HEIGHT * s
        x = (WIDTH - w) / 2 + pan_x * p
        y = (HEIGHT - h) / 2 + pan_y * p
        return (x, y)

    return scale_fn, position_fn


def _build_scene_clip(bg_path: Path, overlay_path: Path, audio_path: Path, scene_index: int) -> "CompositeVideoClip":
    narration_audio = AudioFileClip(str(audio_path)).with_effects(
        [afx.AudioFadeIn(0.08), afx.AudioFadeOut(0.08)]
    )
    duration = max(narration_audio.duration + SCENE_PADDING, MIN_SCENE_DURATION)

    scale_fn, position_fn = _motion_profile(scene_index, duration)

    bg_clip = (
        ImageClip(str(bg_path))
        .with_duration(duration)
        .resized(new_size=scale_fn)
        .with_position(position_fn)
    )
    overlay_clip = ImageClip(str(overlay_path)).with_duration(duration).with_position("center")

    scene = CompositeVideoClip([bg_clip, overlay_clip], size=(WIDTH, HEIGHT)).with_duration(duration)
    scene = scene.with_audio(narration_audio)
    return scene


def _apply_crossfades(clips: list) -> list:
    """장면 사이 하드컷 대신 짧은 크로스페이드를 주기 위해 각 클립의 mask에
    CrossFadeIn/Out을 적용한다 (오디오는 건드리지 않음 — 위 CROSSFADE_DURATION
    주석 참고). 첫 클립은 페이드인, 마지막 클립은 페이드아웃이 필요 없다.
    """
    faded = []
    last_idx = len(clips) - 1
    for idx, clip in enumerate(clips):
        effects = []
        if idx > 0:
            effects.append(vfx.CrossFadeIn(CROSSFADE_DURATION))
        if idx < last_idx:
            effects.append(vfx.CrossFadeOut(CROSSFADE_DURATION))
        faded.append(clip.with_effects(effects) if effects else clip)
    return faded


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

        clips.append(_build_scene_clip(bg_path, overlay_path, audio_path, scene_index=i))

    clips = _apply_crossfades(clips)

    final = concatenate_videoclips(clips, method="compose", padding=-CROSSFADE_DURATION)

    bgm_path = music.get_background_track_path(final.duration)
    bgm = (
        AudioFileClip(str(bgm_path))
        .with_effects([afx.AudioLoop(duration=final.duration), afx.MultiplyVolume(BGM_VOLUME)])
    )
    mixed_audio = CompositeAudioClip([final.audio, bgm])
    final = final.with_audio(mixed_audio)

    # 영상 전체 시작/끝에 짧은 블랙 페이드 (영상 + 오디오 모두)
    final = final.with_effects(
        [
            vfx.FadeIn(INTRO_OUTRO_FADE),
            vfx.FadeOut(INTRO_OUTRO_FADE),
            afx.AudioFadeIn(INTRO_OUTRO_FADE),
            afx.AudioFadeOut(INTRO_OUTRO_FADE),
        ]
    )

    # 장면마다 CrossFadeIn/Out을 적용하면서 각 장면 클립에 알파 마스크가 생겼고,
    # concatenate_videoclips(method="compose")가 이를 그대로 이어받아 최종 클립의
    # mask까지 non-None이 되어버린다. 크로스페이드로 인한 화면 블렌딩은 이미
    # 합성 시점에 실제 RGB 픽셀에 반영되어 있으므로(각 장면의 compose_on 호출),
    # 최종 결과물에는 알파 채널이 전혀 필요 없다. mask를 지워주지 않으면
    # write_videofile이 매 프레임 마스크까지 계산해 RGBA(yuva420p)로 인코딩하게
    # 되는데, 이게 h264/mp4와 궁합이 아주 나빠서 인코딩이 비정상적으로 느려지고
    # (프로세스가 끝나지 않거나) 깨진(moov atom not found) 파일이 만들어진다.
    final = final.without_mask()

    out_path = out_dir / "reel.mp4"
    final.write_videofile(
        str(out_path),
        fps=30,
        codec="libx264",
        audio_codec="aac",
        bitrate=VIDEO_BITRATE,
        audio_bitrate=AUDIO_BITRATE,
        # 크로스페이드(CrossFadeIn/Out)가 클립에 알파 마스크를 남겨서, 지정하지
        # 않으면 moviepy가 yuva420p(알파 포함)를 골라버린다. libx264는 알파를
        # 인코딩할 수 없어서 ffmpeg가 끝까지 못 쓰고 죽는("Broken pipe") 원인이
        # 됐었다. 최종 출력은 어차피 불투명 영상이므로 명시적으로 yuv420p 고정.
        pixel_format="yuv420p",
        logger=None,
    )

    # 중간 산출물(장면별 배경/오버레이/내레이션)은 mp4 조립 후에는 필요 없다.
    # docs/로 발행되는 경로일 경우 이것까지 커밋되면 저장소가 불필요하게 커지므로
    # 항상 정리한다.
    shutil.rmtree(scenes_dir, ignore_errors=True)

    return out_path
