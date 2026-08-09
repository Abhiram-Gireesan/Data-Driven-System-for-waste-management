"""Safe demo vision layer for D-SWar."""
from pathlib import Path
from PIL import Image, ImageStat

def analyze_food_waste(image_path):
    """Produce a deterministic visual demo summary, never a weight measurement.

    A photo cannot reliably establish kilogram mass without calibrated hardware,
    depth information, or a trained/validated model. This function only derives
    a simple brightness/color signal to make the prototype interaction tangible.
    """
    try:
        image = Image.open(Path(image_path)).convert("RGB")
        stat = ImageStat.Stat(image.resize((80, 80)))
        r, g, b = stat.mean
        if g >= r and g >= b:
            category, confidence = "Vegetable / salad", 72
        elif r >= g:
            category, confidence = "Prepared food / curry", 68
        else:
            category, confidence = "Rice / grains", 64
        return {"category": category, "confidence": confidence,
                "note": "Demo visual classification only. Enter the measured waste weight manually."}
    except Exception:
        return {"category": "Mixed food waste", "confidence": 55,
                "note": "Demo visual classification only. Enter the measured waste weight manually."}
