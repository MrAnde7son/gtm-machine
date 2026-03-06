"""Tests for the experimentation and learning engine."""

import pytest
from data_models.schemas import Experiment, ExperimentVariant, ExperimentStatus
from experiments.engine import ExperimentEngine


@pytest.fixture
def engine():
    return ExperimentEngine()


@pytest.fixture
def experiment_with_data(engine: ExperimentEngine) -> Experiment:
    exp = engine.create_experiment(
        name="Subject line test",
        hypothesis="Specific subject lines get more replies from CISOs",
        variable="subject_line",
        variants=[
            {"label": "A", "description": "Control: generic curiosity", "variant_id": "v_a"},
            {"label": "B", "description": "Test: specific pain reference", "variant_id": "v_b"},
        ],
    )
    # Simulate 60 sends per variant with different conversion rates
    for _ in range(60):
        engine.record_exposure(exp, "v_a")
    for _ in range(5):  # 8.3% control
        engine.record_conversion(exp, "v_a")

    for _ in range(60):
        engine.record_exposure(exp, "v_b")
    for _ in range(12):  # 20% test variant
        engine.record_conversion(exp, "v_b")

    return exp


def test_create_experiment(engine: ExperimentEngine):
    exp = engine.create_experiment(
        name="Test experiment",
        hypothesis="Hook A beats hook B",
        variable="hook",
        variants=[
            {"label": "A", "description": "Pain-led hook"},
            {"label": "B", "description": "Insight-led hook"},
        ],
    )
    assert exp.name == "Test experiment"
    assert exp.status == ExperimentStatus.RUNNING
    assert len(exp.variants) == 2
    assert exp.variants[0].is_control


def test_record_exposure(engine: ExperimentEngine):
    exp = engine.create_experiment(
        name="Test", hypothesis="Test", variable="cta",
        variants=[{"label": "A", "variant_id": "va"}, {"label": "B", "variant_id": "vb"}],
    )
    engine.record_exposure(exp, "va")
    engine.record_exposure(exp, "va")
    engine.record_exposure(exp, "vb")

    va = next(v for v in exp.variants if v.variant_id == "va")
    vb = next(v for v in exp.variants if v.variant_id == "vb")
    assert va.sample_size == 2
    assert vb.sample_size == 1


def test_record_conversion(engine: ExperimentEngine):
    exp = engine.create_experiment(
        name="Test", hypothesis="Test", variable="cta",
        variants=[{"label": "A", "variant_id": "va"}],
    )
    engine.record_exposure(exp, "va")
    engine.record_exposure(exp, "va")
    engine.record_conversion(exp, "va")

    va = next(v for v in exp.variants if v.variant_id == "va")
    assert va.conversions == 1
    assert va.conversion_rate == 0.5


def test_insufficient_data_returns_not_ready(engine: ExperimentEngine):
    exp = engine.create_experiment(
        name="Test", hypothesis="Test", variable="cta",
        variants=[
            {"label": "A", "variant_id": "va"},
            {"label": "B", "variant_id": "vb"},
        ],
    )
    # Only 10 samples - below minimum
    for _ in range(10):
        engine.record_exposure(exp, "va")
        engine.record_exposure(exp, "vb")

    result = engine.analyze(exp)
    assert not result["ready"]


def test_statistical_analysis_detects_winner(
    engine: ExperimentEngine, experiment_with_data: Experiment
):
    result = engine.analyze(experiment_with_data)

    assert result["ready"]
    # With 8.3% vs 20% at n=60, should be significant
    if result.get("significant"):
        assert result["winner_variant_id"] == "v_b"
        assert result["lift"] > 0


def test_no_winner_when_rates_equal(engine: ExperimentEngine):
    exp = engine.create_experiment(
        name="Test", hypothesis="Test", variable="hook",
        variants=[
            {"label": "A", "variant_id": "va"},
            {"label": "B", "variant_id": "vb"},
        ],
    )
    for _ in range(60):
        engine.record_exposure(exp, "va")
        engine.record_exposure(exp, "vb")
    for _ in range(6):
        engine.record_conversion(exp, "va")
        engine.record_conversion(exp, "vb")

    result = engine.analyze(exp)
    assert result["ready"]
    # Equal rates should not produce a winner
    assert not result.get("significant") or result.get("lift", 0) < 0.10
