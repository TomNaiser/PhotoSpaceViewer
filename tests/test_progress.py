import numpy as np
from PIL import Image

from atlas.catalog import Catalog
from scripts.verification_support import SyntheticEncoder
from atlas.layout import _reference
from atlas.pipeline import run
from atlas.progress import PhaseProgress


def test_mapping_reports_real_image_counts_and_completion(tmp_path):
    source, project = tmp_path / "images", tmp_path / "project"
    source.mkdir()
    for i in range(3):
        Image.new("RGB", (40, 50), (i*70, 40, 130)).save(source / f"{i}.png")
    with Catalog(project) as catalog:
        catalog.add_root(source)
    events = []
    report = run(project, SyntheticEncoder(), batch_size=1, metrics=events.append)
    assert report["placed"] == 3
    analysis = [event for event in events if event.stage == "embedding"]
    assert [(event.completed, event.total) for event in analysis] == [(0, 3), (1, 3), (2, 3), (3, 3)]
    placement = [event for event in events if event.stage == "placement"]
    assert (placement[-1].completed, placement[-1].total) == (3, 3)
    assert events[0].stage == "scan"
    assert events[-1].stage == "done"


def test_cancelled_mapping_never_reports_done(tmp_path):
    source, project = tmp_path / "images", tmp_path / "project"
    source.mkdir()
    Image.new("RGB", (40, 50)).save(source / "one.png")
    with Catalog(project) as catalog:
        catalog.add_root(source)
    events = []
    result = run(project, SyntheticEncoder(), cancel=lambda: True, metrics=events.append)
    assert result["cancelled"]
    assert not any(event.stage == "done" for event in events)


def test_actual_umap_reports_completed_optimization_steps():
    features = np.random.default_rng(42).normal(size=(12, 8)).astype(np.float32)
    events = []
    _reference(features, metrics=events.append)
    epochs = [event for event in events if event.stage == "optimization"]
    assert epochs
    assert epochs[0].completed == 0
    assert epochs[-1].completed == epochs[-1].total == 250


def test_phase_percent_and_remaining_time_are_based_on_measured_work():
    phase = PhaseProgress("embedding", "Bilder analysieren", 5, 10)
    assert phase.percent == 50
    assert "5 / 10 Bilder" in phase.details(10, 5)
    assert "noch ca. 0:05" in phase.details(10, 5)


def test_unknown_total_never_invents_percent_or_remaining_time():
    phase = PhaseProgress("scan", "Fotoordner durchsuchen", 500)
    assert phase.percent is None
    assert "500 Bilder" in phase.details(30, 30)
    assert "noch ca." not in phase.details(30, 30)
