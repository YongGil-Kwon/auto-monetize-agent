"""배경음악 소스.

기본값은 저작권 걱정이 전혀 없는 '합성 앰비언트 패드'를 코드로 직접 생성한다
(완전히 생성된 소리라 라이선스 이슈가 없다. 다만 퀄리티는 단순한 배경음 수준).

더 좋은 음질을 원하면, Pixabay Music(https://pixabay.com/music/, 출처 표시 불필요
라이선스) 등에서 무료 음원을 받아 assets/music/bgm.mp3 로 저장해두면 그걸 우선
사용한다.
"""

import wave
from pathlib import Path

import numpy as np

import config

USER_MUSIC_PATH = config.ASSETS_DIR / "music" / "bgm.mp3"
GENERATED_MUSIC_PATH = config.ASSETS_DIR / "music" / "_generated_ambient.wav"

SAMPLE_RATE = 44100
# 부드러운 Am7 느낌의 패드 코드
_CHORD_FREQS = [220.00, 261.63, 329.63, 392.00]


def _synthesize_ambient_pad(duration_sec: float) -> np.ndarray:
    t = np.linspace(0, duration_sec, int(SAMPLE_RATE * duration_sec), endpoint=False)
    wave_sum = np.zeros_like(t)
    for freq in _CHORD_FREQS:
        wave_sum += np.sin(2 * np.pi * freq * t)
    wave_sum /= len(_CHORD_FREQS)

    # 아주 느린 LFO로 미세하게 출렁이는 느낌
    lfo = 0.85 + 0.15 * np.sin(2 * np.pi * 0.08 * t)
    wave_sum *= lfo

    # 심플한 에코로 공간감
    delay_samples = int(SAMPLE_RATE * 0.35)
    echo = np.zeros_like(wave_sum)
    if delay_samples < len(wave_sum):
        echo[delay_samples:] = wave_sum[:-delay_samples] * 0.25
    mixed = wave_sum + echo

    fade_len = min(int(SAMPLE_RATE * 1.5), len(mixed) // 2)
    if fade_len > 0:
        fade_curve = np.linspace(0, 1, fade_len)
        mixed[:fade_len] *= fade_curve
        mixed[-fade_len:] *= fade_curve[::-1]

    peak = np.max(np.abs(mixed)) or 1.0
    mixed = mixed / peak * 0.5  # 내레이션보다 한참 낮은 배경 레벨
    return mixed


def _write_wav(samples: np.ndarray, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (samples * 32767).astype(np.int16)
    with wave.open(str(out_path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SAMPLE_RATE)
        f.writeframes(pcm.tobytes())


def get_background_track_path(min_duration_sec: float) -> Path:
    """사용 가능한 배경음악 파일 경로를 반환 (사용자 제공 파일 우선, 없으면 생성)."""
    if USER_MUSIC_PATH.exists():
        return USER_MUSIC_PATH

    samples = _synthesize_ambient_pad(max(min_duration_sec, 8.0))
    _write_wav(samples, GENERATED_MUSIC_PATH)
    return GENERATED_MUSIC_PATH
