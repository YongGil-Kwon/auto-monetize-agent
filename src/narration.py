"""edge-tts로 한국어 AI 내레이션 음성을 생성.

edge-tts는 Microsoft Edge의 온라인 TTS 음성을 무료로 쓸 수 있게 해주는
비공식 라이브러리로, API 키가 필요 없다. 합성 음성이라 저작권 문제가 없다.
"""

import asyncio
from pathlib import Path

import edge_tts

DEFAULT_VOICE = "ko-KR-SunHiNeural"  # 여성 음성. 남성은 "ko-KR-InJoonNeural"


async def _synthesize_async(text: str, voice: str, rate: str, out_path: Path) -> None:
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    await communicate.save(str(out_path))


def synthesize(text: str, out_path: Path, voice: str = DEFAULT_VOICE, rate: str = "+0%") -> Path:
    """text를 voice로 읽은 mp3를 out_path에 저장하고 경로를 반환.

    rate: "-10%"처럼 기본 속도 대비 증감률. 너무 빠르면 기계적으로 들리므로
    살짝 느리게(-5~-15%) 주면 더 자연스럽다.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(_synthesize_async(text, voice, rate, out_path))
    return out_path
