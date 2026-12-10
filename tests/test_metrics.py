"""Unit tests for the forecast accuracy measures."""
import numpy as np
import pytest

from bikeshare import metrics


def test_mae_wape_bias_on_toy_example():
    y = np.array([100.0, 200.0, 300.0])
    yhat = np.array([110.0, 180.0, 300.0])
    assert metrics.mae(y, yhat) == pytest.approx(10.0)
    assert metrics.wape(y, yhat) == pytest.approx(30 / 600)
    assert metrics.bias_pct(y, yhat) == pytest.approx(-10 / 600)


def test_coverage_counts_bounds_inclusively():
    y = np.array([1.0, 2.0, 3.0, 4.0])
    assert metrics.coverage(y, np.array([1, 3, 0, 5.0]), np.array([1, 4, 3, 6.0])) == pytest.approx(0.5)


def test_mase_scaling():
    assert metrics.mase([10, 20], [12, 18], [2, 2]) == pytest.approx(1.0)
