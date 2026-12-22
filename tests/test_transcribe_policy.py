"""Tests for the long-recording model policy and GPU device selection."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.srt_daemon.config import Config
from src.srt_daemon.transcribe import (
    Transcriber,
    best_cuda_compute_type,
    probe_media_duration,
)

needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None, reason="ffmpeg is not installed"
)


def transcriber(config: Config, **kwargs: object) -> Transcriber:
    """Build a Transcriber without touching models or diarizers."""
    return Transcriber(config, **kwargs)


def with_transcribe(config: Config, **values: object) -> Config:
    """Merge values into the transcribe block of a test config."""
    block = dict(config._data.get("transcribe") or {})
    block.update(values)
    config._data["transcribe"] = block
    return config


class TestProbeDuration:
    @needs_ffmpeg
    def test_reads_media_duration(self, tmp_path: Path) -> None:
        wav = tmp_path / "clip.wav"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-v", "error",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                str(wav),
            ],
            check=True,
            capture_output=True,
        )

        duration = probe_media_duration(wav)

        assert 2.5 < duration < 3.5

    def test_missing_file_returns_zero(self, tmp_path: Path) -> None:
        assert probe_media_duration(tmp_path / "nope.wav") == 0.0


BEST_CUDA = "src.srt_daemon.transcribe.best_cuda_compute_type"


def fake_ctranslate2(supported: set[str]) -> MagicMock:
    module = MagicMock()
    module.get_supported_compute_types.return_value = supported
    return module


class TestDeviceAttempts:
    def test_auto_tries_gpu_then_cpu(self, temp_config: Config) -> None:
        with_transcribe(temp_config, device="auto", compute_type="auto")

        with patch(BEST_CUDA, return_value="float16"):
            attempts = transcriber(temp_config)._device_attempts()

        assert attempts == [("cuda", "float16"), ("cpu", "int8")]

    def test_auto_uses_int8_on_pascal(self, temp_config: Config) -> None:
        with_transcribe(temp_config, device="auto", compute_type="auto")

        with patch(BEST_CUDA, return_value="int8"):
            attempts = transcriber(temp_config)._device_attempts()

        assert attempts == [("cuda", "int8"), ("cpu", "int8")]

    def test_cpu_only(self, temp_config: Config) -> None:
        with_transcribe(temp_config, device="cpu", compute_type="int8")

        assert transcriber(temp_config)._device_attempts() == [("cpu", "int8")]

    def test_cuda_falls_back_to_cpu(self, temp_config: Config) -> None:
        with_transcribe(temp_config, device="cuda", compute_type="auto")

        with patch(BEST_CUDA, return_value="float16"):
            attempts = transcriber(temp_config)._device_attempts()

        assert attempts[0] == ("cuda", "float16")
        assert attempts[-1] == ("cpu", "int8")

    def test_explicit_compute_type_is_kept(self, temp_config: Config) -> None:
        with_transcribe(temp_config, device="cuda", compute_type="int8_float16")

        assert transcriber(temp_config)._device_attempts()[0] == ("cuda", "int8_float16")


class TestBestCudaComputeType:
    def test_turing_and_newer_get_float16(self) -> None:
        module = fake_ctranslate2({"float16", "int8_float16", "int8", "float32"})
        with patch.dict("sys.modules", {"ctranslate2": module}):
            assert best_cuda_compute_type() == "float16"

    def test_pascal_gets_int8(self) -> None:
        # What CTranslate2 4.7 reports for a Quadro P1000 (CC 6.1).
        module = fake_ctranslate2({"int8_float32", "float32", "int8"})
        with patch.dict("sys.modules", {"ctranslate2": module}):
            assert best_cuda_compute_type() == "int8"

    def test_float32_only(self) -> None:
        module = fake_ctranslate2({"float32"})
        with patch.dict("sys.modules", {"ctranslate2": module}):
            assert best_cuda_compute_type() == "float32"

    def test_query_failure_keeps_old_default(self) -> None:
        module = MagicMock()
        module.get_supported_compute_types.side_effect = RuntimeError("no CUDA")
        with patch.dict("sys.modules", {"ctranslate2": module}):
            assert best_cuda_compute_type() == "float16"


class TestLongRecordingPolicy:
    def test_switches_to_medium_when_long(self, temp_config: Config) -> None:
        with_transcribe(
            temp_config,
            model="large-v3",
            long_media={"enabled": True, "threshold_minutes": 10, "model": "medium"},
        )
        subject = transcriber(temp_config)
        assert subject._model_name == "large-v3"

        with patch("src.srt_daemon.transcribe.probe_media_duration", return_value=3600.0):
            subject._apply_long_media_policy(Path("lecture.mp4"))

        assert subject._model_name == "medium"

    def test_explicit_model_wins(self, temp_config: Config) -> None:
        with_transcribe(
            temp_config,
            long_media={"enabled": True, "threshold_minutes": 10, "model": "medium"},
        )
        subject = transcriber(temp_config, model="large-v3")

        with patch("src.srt_daemon.transcribe.probe_media_duration", return_value=7200.0):
            subject._apply_long_media_policy(Path("lecture.mp4"))

        assert subject._model_name == "large-v3"

    def test_short_recording_keeps_the_model(self, temp_config: Config) -> None:
        with_transcribe(
            temp_config,
            model="large-v3",
            long_media={"enabled": True, "threshold_minutes": 30, "model": "medium"},
        )
        subject = transcriber(temp_config)

        with patch("src.srt_daemon.transcribe.probe_media_duration", return_value=600.0):
            subject._apply_long_media_policy(Path("clip.mp4"))

        assert subject._model_name == "large-v3"

    def test_policy_can_be_disabled(self, temp_config: Config) -> None:
        with_transcribe(
            temp_config,
            model="large-v3",
            long_media={"enabled": False, "threshold_minutes": 1, "model": "medium"},
        )
        subject = transcriber(temp_config)

        with patch("src.srt_daemon.transcribe.probe_media_duration", return_value=7200.0):
            subject._apply_long_media_policy(Path("long.mp4"))

        assert subject._model_name == "large-v3"


class TestModelLoadingFallback:
    def test_cuda_failure_falls_back_to_cpu(self, temp_config: Config) -> None:
        with_transcribe(temp_config, device="auto", compute_type="auto")
        subject = transcriber(temp_config)
        calls: list[str] = []

        class FakeModel:
            def __init__(self, name: str, device: str, compute_type: str, cpu_threads: int):
                calls.append(device)
                if device == "cuda":
                    raise RuntimeError("no CUDA driver")

        with patch("faster_whisper.WhisperModel", FakeModel), patch(
            BEST_CUDA, return_value="float16"
        ):
            model = subject._ensure_asr()

        assert isinstance(model, FakeModel)
        assert calls == ["cuda", "cpu"]
        assert subject._device == "cpu"
        assert subject._compute_type == "int8"


class TestGpuOutOfMemoryFallback:
    """Decoding can run out of VRAM after a successful load (P1000 + large-v3)."""

    @staticmethod
    def fake_model(device: str, fail_with: str = ""):
        from types import SimpleNamespace

        def segments():
            if fail_with:
                raise RuntimeError(fail_with)
            yield SimpleNamespace(start=0.0, end=1.0, text=device, words=[])

        def transcribe(path, **options):
            info = SimpleNamespace(language="en", duration=1.0, language_probability=0.9)
            return segments(), info

        return SimpleNamespace(transcribe=transcribe, device=device)

    def test_cuda_oom_redoes_file_on_cpu(self, temp_config: Config, tmp_path: Path) -> None:
        with_transcribe(temp_config, device="auto", compute_type="auto", vad_filter=True)
        subject = transcriber(temp_config)
        loads: list[str] = []

        def ensure(self):
            if self._asr is None:
                loads.append(self._device)
                fail = "CUDA failed with error out of memory" if self._device != "cpu" else ""
                self._asr = TestGpuOutOfMemoryFallback.fake_model(self._device, fail)
                if self._device != "cpu":
                    self._device = "cuda"
            return self._asr

        with patch.object(Transcriber, "_ensure_asr", ensure):
            segments, _, _ = subject._run_asr(tmp_path / "a.wav")

        assert [s.text for s in segments] == ["cpu"]
        assert loads == ["auto", "cpu"]
        assert subject._device == "cpu"
        assert subject._compute_type == "int8"

    @pytest.mark.parametrize("fails_early", [True, False])
    def test_missing_cuda_runtime_redoes_file_on_cpu(
        self, temp_config: Config, tmp_path: Path, fails_early: bool
    ) -> None:
        """The EXE on a PC with an NVIDIA card but no CUDA runtime.

        cuBLAS is loaded lazily: with language detection the error comes from
        transcribe() itself, with a fixed language only while decoding.
        """
        message = "Library cublas64_12.dll is not found or cannot be loaded"
        with_transcribe(temp_config, device="auto", compute_type="auto", vad_filter=True)
        subject = transcriber(temp_config)
        calls: list[str] = []

        def ensure(self):
            device = "cpu" if self._device == "cpu" else "cuda"
            self._device = device
            model = TestGpuOutOfMemoryFallback.fake_model(
                device, message if device == "cuda" else ""
            )
            inner = model.transcribe

            def transcribe(path, **options):
                calls.append(device)
                if fails_early and device == "cuda":
                    raise RuntimeError(message)
                return inner(path, **options)

            model.transcribe = transcribe
            return model

        with patch.object(Transcriber, "_ensure_asr", ensure):
            segments, _, _ = subject._run_asr(tmp_path / "a.wav")

        assert [s.text for s in segments] == ["cpu"]
        assert calls == ["cuda", "cpu"]  # no pointless retry without VAD
        assert subject._compute_type == "int8"

    def test_oom_on_cpu_is_raised(self, temp_config: Config, tmp_path: Path) -> None:
        with_transcribe(temp_config, device="cpu", compute_type="int8")
        subject = transcriber(temp_config)
        model = self.fake_model("cpu", "out of memory")

        with patch.object(Transcriber, "_ensure_asr", lambda self: model):
            with pytest.raises(RuntimeError, match="out of memory"):
                subject._run_asr(tmp_path / "a.wav")

    def test_other_cuda_errors_are_raised(self, temp_config: Config, tmp_path: Path) -> None:
        with_transcribe(temp_config, device="cuda", compute_type="int8")
        subject = transcriber(temp_config)
        model = self.fake_model("cuda", "cuDNN failed")

        with patch.object(Transcriber, "_ensure_asr", lambda self: model):
            with pytest.raises(RuntimeError, match="cuDNN"):
                subject._run_asr(tmp_path / "a.wav")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows DLL search only")
class TestCudaDllDirs:
    @pytest.mark.parametrize("frozen", [True, False])
    def test_exe_uses_the_runtime_of_python_on_path(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, frozen: bool
    ) -> None:
        from src.srt_daemon import transcribe

        python = tmp_path / "Python"
        dll_dir = python / "Lib" / "site-packages" / "nvidia" / "cublas" / "bin"
        dll_dir.mkdir(parents=True)
        (python / "python.exe").write_bytes(b"")
        monkeypatch.setattr(transcribe, "_cuda_dll_dirs_registered", False)
        monkeypatch.setattr(sys, "frozen", frozen, raising=False)
        monkeypatch.setattr("site.getsitepackages", lambda: [])
        monkeypatch.setattr("site.getusersitepackages", lambda: str(tmp_path / "none"))
        monkeypatch.setenv("PATH", str(python))
        added: list[str] = []
        monkeypatch.setattr(os, "add_dll_directory", added.append)

        transcribe.register_cuda_dll_dirs()

        assert added == ([str(dll_dir)] if frozen else [])
        assert os.environ["PATH"].startswith(str(dll_dir)) is frozen


class TestCudaAllocator:
    """CTranslate2 should default to CUDA's async allocator (fits large-v3 in 4 GB)."""

    def test_sets_async_when_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from src.srt_daemon.transcribe import configure_cuda_allocator

        monkeypatch.delenv("CT2_CUDA_ALLOCATOR", raising=False)

        assert configure_cuda_allocator() == "cuda_malloc_async"
        assert os.environ["CT2_CUDA_ALLOCATOR"] == "cuda_malloc_async"

    def test_user_value_wins(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from src.srt_daemon.transcribe import configure_cuda_allocator

        monkeypatch.setenv("CT2_CUDA_ALLOCATOR", "cub_caching")

        assert configure_cuda_allocator() == "cub_caching"
        assert os.environ["CT2_CUDA_ALLOCATOR"] == "cub_caching"

    def test_set_before_model_loads(
        self, temp_config: Config, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("CT2_CUDA_ALLOCATOR", raising=False)
        with_transcribe(temp_config, device="cuda", compute_type="int8")
        subject = transcriber(temp_config)
        seen: list[str] = []

        class FakeModel:
            def __init__(self, name: str, device: str, compute_type: str, cpu_threads: int):
                seen.append(os.environ.get("CT2_CUDA_ALLOCATOR", ""))

        with patch("faster_whisper.WhisperModel", FakeModel):
            subject._ensure_asr()

        assert seen == ["cuda_malloc_async"]
