"""Run: python -m pytest tests  (needs pyannote.audio installed)."""
import numpy as np
from pyannote.core import Annotation, Segment

from alicevoice.diarize import summarize


def test_summarize_overlap_and_embeddings():
    ann = Annotation()
    ann[Segment(0.5, 10.5)] = "SPEAKER_00"
    ann[Segment(11.5, 15.0)] = "SPEAKER_01"
    ann[Segment(16.5, 22.0)] = "SPEAKER_00"
    ann[Segment(21.0, 24.0)] = "SPEAKER_01"          # overlaps 21.0-22.0
    emb = np.array([[0.1, 0.2], [np.nan, np.nan]])     # 2nd speaker: no embedding
    doc = summarize(ann, emb, 27.0)
    assert doc["overlaps"] == [[21.0, 22.0]]
    assert doc["overlap_s"] == 1.0
    assert doc["speech_s"] == 10.0 + 3.5 + 7.5
    assert doc["speakers"]["SPEAKER_00"]["total_s"] == 15.5
    assert doc["speakers"]["SPEAKER_00"]["embedding"] == [0.1, 0.2]
    assert doc["speakers"]["SPEAKER_01"]["embedding"] is None
    assert len(doc["turns"]) == 4
