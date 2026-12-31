"""Journey energy estimation module.

Physics baseline:
    base_energy_kwh = distance_km * consumption_kwh_per_km
    required_energy_kwh = base_energy_kwh * (1 + reserve_pct / 100)

ML note:
    A Ridge Regression calibrator is provided and evaluated with k-fold CV.
    It is ONLY selected if sufficient logged trip observations (>= 40) exist
    AND its cross-validated MAE strictly improves upon the physics baseline.
    Every estimate explicitly sets is_estimate=True and records estimation_source.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import KFold


@dataclass(frozen=True)
class EnergyEstimate:
    distance_km: float
    consumption_kwh_per_km: float
    reserve_pct: float
    base_energy_kwh: float
    reserve_energy_kwh: float
    required_energy_kwh: float
    estimation_source: str  # "physics_formula" | "ml_ridge_calibrated"
    is_estimate: bool = True


def compute_usable_capacity_kwh(rated_capacity_kwh: float, soc_pct: float, soh_pct: float) -> float:
    """Compute realistic usable energy accounting for both charge state and degradation."""
    if rated_capacity_kwh <= 0:
        return 0.0
    soc = max(0.0, min(100.0, soc_pct)) / 100.0
    soh = max(0.0, min(100.0, soh_pct)) / 100.0
    return round(rated_capacity_kwh * soc * soh, 4)


def estimate_journey_energy(
    distance_km: float,
    consumption_kwh_per_km: float,
    reserve_pct: float = 20.0,
    ml_correction_factor: Optional[float] = None,
) -> EnergyEstimate:
    if distance_km <= 0:
        raise ValueError("distance_km must be positive")
    if consumption_kwh_per_km <= 0:
        raise ValueError("consumption_kwh_per_km must be positive")
    if reserve_pct < 0 or reserve_pct > 100:
        raise ValueError("reserve_pct must be between 0 and 100")

    base_kwh = distance_km * consumption_kwh_per_km
    source = "physics_formula"
    if ml_correction_factor is not None and 0.6 <= ml_correction_factor <= 1.8:
        base_kwh *= ml_correction_factor
        source = "ml_ridge_calibrated"

    reserve_kwh = base_kwh * (reserve_pct / 100.0)
    required_kwh = base_kwh + reserve_kwh

    return EnergyEstimate(
        distance_km=round(distance_km, 2),
        consumption_kwh_per_km=round(consumption_kwh_per_km, 4),
        reserve_pct=round(reserve_pct, 2),
        base_energy_kwh=round(base_kwh, 4),
        reserve_energy_kwh=round(reserve_kwh, 4),
        required_energy_kwh=round(required_kwh, 4),
        estimation_source=source,
        is_estimate=True,
    )


def evaluate_energy_model_if_available(observations: List[Dict[str, float]]) -> Dict[str, Any]:
    """Train & cross-validate a Ridge model ONLY when >= 40 actual trip records exist."""
    if len(observations) < 40:
        return {
            "activated": False,
            "model_type": "physics_formula",
            "sample_count": len(observations),
            "reason": "Insufficient measured trip observations (< 40). Staying on physics formula.",
            "cv_mae_kwh": None,
            "baseline_mae_kwh": None,
        }

    X = np.array(
        [[o["distance_km"], o["consumption_kwh_per_km"], o.get("ambient_temp_c", 28.0)] for o in observations],
        dtype=float,
    )
    y = np.array([o["measured_energy_kwh"] for o in observations], dtype=float)
    baseline_pred = X[:, 0] * X[:, 1]
    baseline_mae = float(mean_absolute_error(y, baseline_pred))

    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    preds = np.zeros_like(y)
    for train_idx, val_idx in kf.split(X):
        model = Ridge(alpha=1.0)
        model.fit(X[train_idx], y[train_idx])
        preds[val_idx] = model.predict(X[val_idx])
    cv_mae = float(mean_absolute_error(y, preds))

    activated = cv_mae < baseline_mae
    return {
        "activated": activated,
        "model_type": "ridge_regression" if activated else "physics_formula",
        "sample_count": len(observations),
        "cv_mae_kwh": round(cv_mae, 4),
        "baseline_mae_kwh": round(baseline_mae, 4),
        "reason": (
            "Ridge model improved 5-fold CV MAE over physics baseline."
            if activated
            else "Physics baseline retained because CV MAE was equal or better."
        ),
    }
