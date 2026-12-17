"""In-process Supertonic 3. The browser never talks to this model directly."""

from __future__ import annotations

import io
import os
import threading
from pathlib import Path

import numpy as np

from runtime import ARCHIVE_REPO, ARCHIVE_REVISION, PACKAGE_REVISION, model_dir

VOICES = [f"M{index}" for index in range(1, 6)] + [f"F{index}" for index in range(1, 6)]
MODEL_MARKERS = (
    "onnx/tts.json",
    "onnx/unicode_indexer.json",
    "onnx/duration_predictor.onnx",
    "onnx/text_encoder.onnx",
    "onnx/vector_estimator.onnx",
    "onnx/vocoder.onnx",
)

_lock = threading.Lock()
_engine = None


def configure_cache() -> Path:
    path = model_dir()
    os.environ["SUPERTONIC_CACHE_DIR"] = str(path)
    os.environ["SUPERTONIC_MODEL_REVISION"] = PACKAGE_REVISION
    return path


def model_ready() -> bool:
    root = model_dir()
    return all((root / marker).exists() for marker in MODEL_MARKERS)


def engine_importable() -> bool:
    try:
        configure_cache()
        import supertonic  # noqa: F401
    except Exception:
        return False
    return True


def _download_archive(dest: Path) -> None:
    from huggingface_hub import snapshot_download

    snapshot_download(repo_id=ARCHIVE_REPO, revision=ARCHIVE_REVISION, local_dir=str(dest))


def get_engine():
    global _engine
    with _lock:
        if _engine is not None:
            return _engine
        dest = configure_cache()
        from supertonic import TTS

        if not model_ready():
            try:
                _engine = TTS(model="supertonic-3", model_dir=dest, auto_download=True)
                return _engine
            except Exception:
                _download_archive(dest)
        _engine = TTS(model="supertonic-3", model_dir=dest, auto_download=False)
        return _engine


def synthesize(text: str, voice: str, speed: float, lang: str = "ko") -> tuple[bytes, float]:
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("대본이 비어 있습니다.")
    if len(cleaned) > 2000:
        raise ValueError("대본은 2000자 이하로 나눠 주세요.")
    if voice not in VOICES:
        raise ValueError("지원하지 않는 목소리입니다.")
    rate = min(2.0, max(0.7, float(speed)))
    engine = get_engine()
    style = engine.get_voice_style(voice)
    wav, duration = engine.synthesize(cleaned, voice_style=style, lang=lang, speed=rate)
    audio = np.asarray(wav).squeeze()
    seconds = float(np.asarray(duration).reshape(-1)[0])
    buffer = io.BytesIO()
    import soundfile as sf

    sf.write(buffer, audio, int(engine.sample_rate), format="WAV")
    return buffer.getvalue(), seconds
