import os
import threading
from typing import Callable, Optional

import numpy as np
import sherpa_onnx
import sounddevice as sd


class ParakeetSTT:
    """Local speech-to-text engine backed by a downloaded Parakeet ONNX model."""

    def __init__(self, model_dir: str, num_threads: int = 4, sample_rate: int = 16000):
        self.model_dir = model_dir
        self.num_threads = num_threads
        self.sample_rate = sample_rate
        self._recognizer: Optional[sherpa_onnx.OfflineRecognizer] = None
        self._load_lock = threading.Lock()

        self._recording = False
        self._audio_chunks: list[np.ndarray] = []
        self._audio_lock = threading.Lock()
        self._stream: Optional[sd.InputStream] = None
        self._capture_rate: int = sample_rate
        self._level_callback: Optional[Callable[[float], None]] = None

    def load(self) -> None:
        with self._load_lock:
            if self._recognizer is not None:
                return
            encoder = os.path.join(self.model_dir, "encoder.int8.onnx")
            decoder = os.path.join(self.model_dir, "decoder.int8.onnx")
            joiner = os.path.join(self.model_dir, "joiner.int8.onnx")
            tokens = os.path.join(self.model_dir, "tokens.txt")
            for path in (encoder, decoder, joiner, tokens):
                if not os.path.isfile(path):
                    raise FileNotFoundError(f"Missing STT model file: {path}")

            self._recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
                encoder=encoder,
                decoder=decoder,
                joiner=joiner,
                tokens=tokens,
                num_threads=self.num_threads,
                sample_rate=self.sample_rate,
                feature_dim=80,
                model_type="nemo_transducer",
                decoding_method="greedy_search",
            )

    @property
    def is_loaded(self) -> bool:
        return self._recognizer is not None

    @property
    def is_recording(self) -> bool:
        return self._recording

    def start_recording(self, level_callback: Optional[Callable[[float], None]] = None) -> None:
        if self._recording:
            return
        self._level_callback = level_callback
        with self._audio_lock:
            self._audio_chunks.clear()

        def _callback(indata: np.ndarray, frames: int, time_info, status) -> None:
            if not self._recording:
                return
            mono = indata[:, 0].copy()
            with self._audio_lock:
                self._audio_chunks.append(mono)
            if self._level_callback is not None:
                rms = float(np.sqrt(np.mean(np.square(mono)))) if mono.size else 0.0
                # High-sensitivity non-linear boost so normal speech bounces vividly
                level = min(1.0, max(0.0, (rms * 42.0) ** 0.65))
                self._level_callback(level)

        stream = None
        last_error: Optional[Exception] = None
        rates = [self.sample_rate]
        default_rate = self._default_input_rate()
        if default_rate and default_rate not in rates:
            rates.append(default_rate)
        for rate in rates:
            try:
                stream = sd.InputStream(
                    samplerate=rate,
                    channels=1,
                    dtype="float32",
                    blocksize=512,
                    callback=_callback,
                )
                stream.start()
                self._capture_rate = rate
                break
            except Exception as exc:
                last_error = exc
                if stream is not None:
                    try:
                        stream.close()
                    except Exception:
                        pass
                    stream = None
        if stream is None:
            self._recording = False
            self._stream = None
            raise last_error or RuntimeError("Unable to open audio input stream")

        self._stream = stream
        self._recording = True

    def _default_input_rate(self) -> Optional[int]:
        try:
            info = sd.query_devices(None, "input")
            rate = int(round(float(info["default_samplerate"])))
            return rate if rate > 0 else None
        except Exception:
            return None

    def stop_recording(self) -> np.ndarray:
        self._recording = False
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None
        with self._audio_lock:
            if not self._audio_chunks:
                return np.zeros(0, dtype=np.float32)
            audio = np.concatenate(self._audio_chunks, axis=0)
            self._audio_chunks.clear()
        if self._capture_rate != self.sample_rate and audio.size > 1:
            duration = audio.size / float(self._capture_rate)
            target_len = int(round(duration * self.sample_rate))
            if target_len > 1:
                src_x = np.linspace(0.0, duration, audio.size, endpoint=False)
                dst_x = np.linspace(0.0, duration, target_len, endpoint=False)
                audio = np.interp(dst_x, src_x, audio).astype(np.float32)
        return audio

    def transcribe(self, audio: np.ndarray) -> str:
        if audio.size < int(self.sample_rate * 0.15):
            return ""
        if self._recognizer is None:
            self.load()
        stream = self._recognizer.create_stream()
        stream.accept_waveform(self.sample_rate, audio)
        self._recognizer.decode_stream(stream)
        return (stream.result.text or "").strip()
