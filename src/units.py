"""COORD-10. Only explicit unit pairs, never magnitude-based inference."""

from math import isclose, isfinite, pi

from workflows import require


def number(x):
    require(type(x) in (int, float) and isfinite(x), "Expected finite number")
    return x


def xyz(v):
    require(isinstance(v, (list, tuple)) and len(v) == 3, "Expected XYZ")
    return [number(x) for x in v]


def convert(value, unit, target):
    pairs = {
        ("mm", "m"): 0.001,
        ("m", "m"): 1,
        ("deg", "deg"): 1,
        ("deg", "rad"): pi / 180,
        ("rad", "rad"): 1,
        ("%", "ratio"): 0.01,
        ("ratio", "ratio"): 1,
    }
    require(
        (unit, target) in pairs, f"Unresolved or incompatible units {unit} to {target}"
    )
    factor = pairs[unit, target]
    return dict(
        original=value,
        unit=unit,
        target=target,
        factor=factor,
        result=number(number(value) * factor),
    )


def audit(p):
    out = dict(pointer=p["pointer"], source=p["source"], status="REVIEW")
    if p["normal_unit"] == "count":
        return dict(out, status="NON_DIMENSIONAL", state=p["state"])
    try:
        out.update(convert(p["original_value"], p["original_unit"], p["normal_unit"]))
        require(
            isclose(out["result"], number(p["value"]), rel_tol=1e-14, abs_tol=1e-14),
            "Conversion mismatch",
        )
        out["status"] = "MATCH"
    except ValueError as exc:
        out["reason"] = str(exc)
    return out
