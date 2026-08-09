"""Transparent prototype demand prediction and feedback logic.

This is a small multiple-linear-regression-style heuristic, not a trained model.
It deliberately exposes its inputs so the project can later replace it with a
validated ML pipeline.
"""
from datetime import date

DAY_EFFECT = {0: 0.97, 1: 1.00, 2: 1.02, 3: 1.03, 4: 0.94, 5: 0.72, 6: 0.66}

def predict_servings(target_date, meal, correction_factor=1.0, historical_average=180):
    """Return a rounded serving forecast from interpretable prototype features."""
    weekday = target_date.weekday()
    meal_effect = {"Breakfast": 0.68, "Lunch": 1.0, "Dinner": 0.86}.get(meal, 1.0)
    # Academic/workday proxy: weekdays have attendance, weekends are quieter.
    attendance_proxy = 1.0 if weekday < 5 else 0.78
    seasonal_adjustment = 1.03 if target_date.month in (8, 9, 10, 1, 2) else 0.98
    raw = historical_average * DAY_EFFECT[weekday] * meal_effect * attendance_proxy * seasonal_adjustment
    return max(10, round(raw * correction_factor))

def feedback_factor(predicted, actual, waste_kg):
    """Bounded correction factor used in the next related forecast.

    Actual consumption drives the correction; avoid punishing demand twice when
    waste is recorded. Waste adds a small downward planning signal only.
    """
    if not predicted:
        return 1.0
    consumption_signal = actual / predicted
    waste_signal = max(0.94, 1 - min(waste_kg / max(predicted, 1), 0.06))
    return round(min(1.15, max(0.85, consumption_signal * waste_signal)), 3)
