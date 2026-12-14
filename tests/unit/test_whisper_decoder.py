"""Unit tests for FasterWhisperAdapter lazy loading and ffmpeg/PyAV 19 decoding (NO Whisper download)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from backend.adapters.whisper_adapter import FasterWhisperAdapter, decode_audio_to_float32
from backend.config import AppSettings
from backend.domain.errors import AudioProcessingError


def test_whisper_is_strictly_lazy_loaded(tmp_path: Path) -> None:
    adapter = FasterWhisperAdapter(AppSettings(), temp_dir=tmp_path)
    assert adapter.is_loaded is False
    assert "faster_whisper" not in sys.modules


def test_temp_audio_rejects_empty_and_path_traversal(tmp_path: Path) -> None:
    adapter = FasterWhisperAdapter(AppSettings(), temp_dir=tmp_path)
    with pytest.raises(AudioProcessingError):
        adapter.save_temp_audio(b"tiny", filename="a.webm")

    assert adapter.get_temp_audio_path("../etc/passwd") is None
    audio_id, path = adapter.save_temp_audio(b"0" * 512, filename="take1.ogg")
    assert path.suffix == ".ogg"
    assert adapter.get_temp_audio_path(audio_id) == path


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg required to generate synthetic test audio")
def test_decode_audio_ffmpeg_and_pyav19_fallback(tmp_path: Path) -> None:
    webm_file = tmp_path / "sample.webm"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1",
            "-c:a",
            "libopus",
            str(webm_file),
        ],
        check=True,
        capture_output=True,
    )

    arr_ffmpeg = decode_audio_to_float32(webm_file)
    assert isinstance(arr_ffmpeg, np.ndarray)
    assert arr_ffmpeg.dtype == np.float32
    assert 14000 <= arr_ffmpeg.shape[0] <= 18000

    with patch("backend.adapters.whisper_adapter.shutil.which", return_value=None):
        arr_pyav = decode_audio_to_float32(webm_file)
    assert isinstance(arr_pyav, np.ndarray)
    assert arr_pyav.dtype == np.float32
    assert 14000 <= arr_pyav.shape[0] <= 18000
