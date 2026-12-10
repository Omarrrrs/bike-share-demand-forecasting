"""Forecast accuracy measures. Error convention: e = forecast - actual (positive = over-forecast)."""
import numpy as np


def mae(y, yhat) -> float:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float(np.mean(np.abs(yhat - y)))


def wape(y, yhat) -> float:
    """Weighted absolute percentage error = sum|e| / sum(y). Robust to near-zero days, unlike MAPE."""
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float(np.sum(np.abs(yhat - y)) / np.sum(y))


def bias_pct(y, yhat) -> float:
    """Net over- (+) or under- (-) forecast as a share of actual volume."""
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float(np.sum(yhat - y) / np.sum(y))


def mase(y, yhat, scale) -> float:
    """Mean absolute scaled error; scale = in-sample MAE of the weekly seasonal naive method."""
    y, yhat, scale = np.asarray(y, float), np.asarray(yhat, float), np.asarray(scale, float)
    return float(np.mean(np.abs(yhat - y) / scale))


def coverage(y, lo, hi) -> float:
    y, lo, hi = np.asarray(y, float), np.asarray(lo, float), np.asarray(hi, float)
    return float(np.mean((y >= lo) & (y <= hi)))


def summarise(g) -> dict:
    out = {"n_forecasts": len(g), "MAE": mae(g["y"], g["yhat"]), "WAPE": wape(g["y"], g["yhat"]),
           "bias_pct": bias_pct(g["y"], g["yhat"]), "MASE": mase(g["y"], g["yhat"], g["scale"])}
    if g["lo80"].notna().all():
        out["coverage80"] = coverage(g["y"], g["lo80"], g["hi80"])
        out["coverage95"] = coverage(g["y"], g["lo95"], g["hi95"])
        out["mean_width80"] = float(np.mean(g["hi80"] - g["lo80"]))
    return out
