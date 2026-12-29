"""The resin a print uses, and what it costs at the price in the settings."""

import math
from typing import Any, Dict, Optional, Tuple

from mariner import config
from mariner.file_formats import SlicedModelFile


def resin_of(sliced: SlicedModelFile) -> Tuple[float, float]:
    """What *sliced* says its whole print takes: ml, then g; 0 if not said."""
    return (float(sliced.volume_ml or 0.0), float(sliced.weight_g or 0.0))


def _known(amount: float) -> Optional[float]:
    return round(amount, 2) if amount > 0 else None


def resin_figures(volume_ml: float, weight_g: float) -> Dict[str, Any]:
    """Volume, weight and cost of an amount of resin, None where unknown.

    The cost comes from the price per kilogram when the weight is known,
    else from the price per litre. Without a price for what is known, it is
    None: no cost is made up.
    """
    cost: Optional[float] = None
    per_kg = config.get_resin_price_per_kg()
    per_litre = config.get_resin_price_per_litre()
    if per_kg is not None and weight_g > 0:
        cost = weight_g / 1000 * per_kg
    elif per_litre is not None and volume_ml > 0:
        cost = volume_ml / 1000 * per_litre
    if cost is not None and not math.isfinite(cost):
        cost = None
    return {
        "resin_volume_ml": _known(volume_ml),
        "resin_weight_g": _known(weight_g),
        "resin_cost": round(cost, 2) if cost is not None else None,
        # The money the cost is in, from the configured place; None when it
        # cannot be told, so the page shows the number without a symbol.
        "resin_currency": config.get_resin_currency() if cost is not None else None,
    }
