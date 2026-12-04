from pathlib import Path

import pytest

from app.services.analysis import transcribe as tr


class _Word:
    def __init__(self, word: str, start: float, end: float) -> None:
        self.word = word
        self.start = start
        self.end = end


class _Segment:
    def __init__(self, words: list[_Word]) -> None:
        self.words = words
        self.text = " ".join(w.word for w in words)
        self.start = words[0].start
        self.end = words[-1].end


class _FakeModel:
    def __init__(self, device: str, fail: bool) -> None:
        self.device = device
        self.fail = fail

    def transcribe(self, _path, word_timestamps: bool, vad_filter: bool):
        assert word_timestamps and vad_filter
        if self.fail:
            raise RuntimeError("Library cublas64_12.dll is not found or cannot be loaded")
        return iter([_Segment([_Word(" hi", 0.0, 0.4), _Word(" there", 0.4, 0.9)])]), None


@pytest.fixture(autouse=True)
def _reset_model_cache():
    tr._MODEL = None
    tr._DEVICE = None
    yield
    tr._MODEL = None
    tr._DEVICE = None


def test_falls_back_to_cpu_when_cuda_fails_during_inference(monkeypatch, tmp_path: Path):
    from app.core.config import Settings

    loads: list[str] = []

    def fake_load(device: str, compute_type: str, download_root: str):
        loads.append(device)
        return _FakeModel(device, fail=device == "cuda")

    monkeypatch.setattr(tr, "_load_model", fake_load)
    settings = Settings(env="test", data_dir=str(tmp_path / "data"))
    words, device = tr.transcribe_media(tmp_path / "talk.mp4", settings)

    assert loads == ["cuda", "cpu"]
    assert device == "cpu"
    assert [w["text"] for w in words] == ["hi", "there"]


def test_uses_cuda_when_it_works(monkeypatch, tmp_path: Path):
    from app.core.config import Settings

    monkeypatch.setattr(tr, "_load_model", lambda device, compute_type, download_root: _FakeModel(device, fail=False))
    settings = Settings(env="test", data_dir=str(tmp_path / "data"))
    _words, device = tr.transcribe_media(tmp_path / "talk.mp4", settings)
    assert device == "cuda"
