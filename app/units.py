from fractions import Fraction

# "" means no unit, as in "3 eggs". Merging the shopping list later only
# combines amounts that share the same unit.
UNITS = ["", "tsp", "tbsp", "cup", "oz", "lb", "g", "kg", "ml", "l", "piece", "clove", "can", "pinch"]

MAX_QUANTITY = 10000


def parse_quantity(text):
    """Turn "2", "0.5", "1/2" or "1 1/2" into a float. Returns None if invalid."""
    text = (text or "").strip()
    if not text:
        return None
    try:
        total = sum((Fraction(part) for part in text.split()), Fraction(0))
    except (ValueError, ZeroDivisionError):
        return None
    if total <= 0 or total > MAX_QUANTITY:
        return None
    return float(total)


def format_quantity(value):
    """Show 2.0 as "2" and 0.5 as "0.5"."""
    if value is None:
        return ""
    value = float(value)
    if value == int(value):
        return str(int(value))
    return ("%.2f" % value).rstrip("0").rstrip(".")
