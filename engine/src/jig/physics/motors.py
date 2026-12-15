"""DC motor and servo curves: torque-speed line, operating point, current and stall margin.

The DC motor line tau(w) = tau_stall (1 - w / w_free), current I = I_free + (tau / tau_stall)
(I_stall - I_free), peak power tau_stall w_free / 4 and voltage scaling of stall torque and free
speed by V / 12 follow plugin/skills/ftc-mechanisms/references/motors-and-servos.md section 5
(the standard permanent-magnet DC motor model). Ratings come from data/motors.json.
"""

from __future__ import annotations

import math
from typing import Any

from jig.core import JigError
from jig.physics._base import (
    Check,
    Result,
    calc,
    data,
    fraction,
    load,
    positive,
    required_sf,
)

KGCM_TO_NM = 0.0980665
RPM_TO_RAD_S = 2 * math.pi / 60


def motor_rating(motor: str) -> dict[str, Any]:
    db = data("motors")["motors"]
    if motor not in db:
        raise JigError("unknown_name", f"motor {motor!r} not in the data", options=sorted(db))
    m = dict(db[motor])
    if "stall_torque_Nm" not in m:
        m["stall_torque_Nm"] = m["stall_torque_kgcm"] * KGCM_TO_NM
    return m


def _motor_params(
    motor: str | None,
    stall_torque_Nm: float | None,
    free_speed_rpm: float | None,
    stall_current_A: float | None,
    free_current_A: float | None,
    voltage_V: float | None,
    gear_ratio: float | None,
    efficiency_ratio: float | None,
    motor_count: int,
    r: Result,
) -> dict[str, Any]:
    if motor is not None:
        m = motor_rating(motor)
        src = m["source"]
        r.assumptions.append(
            f"{m['name']}: vendor ratings at {m['voltage_V']} V at the output shaft"
        )
        if m.get("note"):
            r.assumptions.append(m["note"])
    else:
        missing = [
            n
            for n, v in (("stall_torque_Nm", stall_torque_Nm), ("free_speed_rpm", free_speed_rpm))
            if v is None
        ]
        if missing:
            raise JigError(
                "missing_input",
                "give motor (a name) or stall_torque_Nm and free_speed_rpm",
                missing=missing,
            )
        m = {
            "stall_torque_Nm": positive("stall_torque_Nm", stall_torque_Nm),
            "free_speed_rpm": positive("free_speed_rpm", free_speed_rpm),
            "stall_current_A": stall_current_A,
            "free_current_A": free_current_A,
            "voltage_V": 12.0,
        }
        src = "given by the caller"
        r.assumptions.append("motor ratings given by the caller, taken as 12 V values")
    ts = m["stall_torque_Nm"]
    wf = m["free_speed_rpm"]
    is_ = m.get("stall_current_A")
    if_ = m.get("free_current_A")
    scale = 1.0
    if voltage_V is not None:
        v = positive("voltage_V", voltage_V)
        scale = v / m["voltage_V"]
        r.assumptions.append(
            f"stall torque, free speed and stall current scaled by {v:g}/{m['voltage_V']:g} V "
            "(DC motor model)"
        )
    else:
        r.assumptions.append(
            "at the rated 12 V: a loaded battery sags, so pass voltage_V from the team's log"
        )
    ts *= scale
    wf *= scale
    if is_ is not None:
        is_ *= scale
    g = 1.0
    eta = 1.0
    if gear_ratio is not None:
        g = positive("gear_ratio", gear_ratio)
        if efficiency_ratio is None:
            raise JigError(
                "missing_input",
                "an external gear_ratio needs efficiency_ratio (no default)",
                missing=["efficiency_ratio"],
            )
        eta = fraction("efficiency_ratio", efficiency_ratio)
        r.assumptions.append(
            f"external reduction {g:g}:1 at efficiency {eta:g} (an estimate unless measured)"
        )
    n = int(positive("motor_count", motor_count))
    if n > 1:
        r.assumptions.append(f"{n} identical motors sharing the load equally")
    return {
        "stall_torque_Nm": ts * g * eta * n,  # at the mechanism
        "free_speed_rpm": wf / g,
        "stall_current_A": is_,
        "free_current_A": if_,
        "motor_stall_torque_Nm": ts,
        "gear_ratio": g,
        "efficiency_ratio": eta,
        "motor_count": n,
        "source": src,
    }


@calc("motor_curve", "motors")
def motor_curve(
    *,
    motor: str | None = None,
    stall_torque_Nm: float | None = None,
    free_speed_rpm: float | None = None,
    stall_current_A: float | None = None,
    free_current_A: float | None = None,
    voltage_V: float | None = None,
    gear_ratio: float | None = None,
    efficiency_ratio: float | None = None,
    motor_count: int = 1,
) -> Result:
    """Torque-speed line, peak power and the speed at peak power of a DC motor.

    Inputs:
    motor: motor name from the data (or give stall_torque_Nm and free_speed_rpm)
    stall_torque_Nm: stall torque at the output shaft, at 12 V
    free_speed_rpm: free speed at the output shaft, at 12 V
    stall_current_A: stall current
    free_current_A: free current
    voltage_V: battery voltage under load (default: rated 12 V, said so)
    gear_ratio: external reduction after the motor's output (driven/driver)
    efficiency_ratio: efficiency of that reduction (required with gear_ratio)
    motor_count: identical motors driving together
    """
    r = Result(formula="DC motor line tau = tau_s (1 - w/w_f); P_max = tau_s w_f / 4")
    p = _motor_params(
        motor,
        stall_torque_Nm,
        free_speed_rpm,
        stall_current_A,
        free_current_A,
        voltage_V,
        gear_ratio,
        efficiency_ratio,
        motor_count,
        r,
    )
    wf = p["free_speed_rpm"] * RPM_TO_RAD_S
    r.values = {
        "stall_torque_Nm": p["stall_torque_Nm"],
        "free_speed_rpm": p["free_speed_rpm"],
        "free_speed_rad_s": wf,
        "peak_power_W": p["stall_torque_Nm"] * wf / 4,
        "speed_at_peak_power_rpm": p["free_speed_rpm"] / 2,
        "stall_current_A": p["stall_current_A"],
        "free_current_A": p["free_current_A"],
        "source": p["source"],
    }
    return r


@calc("motor_operating_point", "motors")
def motor_operating_point(
    *,
    load_torque_Nm: float,
    safety_factor: float,
    motor: str | None = None,
    stall_torque_Nm: float | None = None,
    free_speed_rpm: float | None = None,
    stall_current_A: float | None = None,
    free_current_A: float | None = None,
    voltage_V: float | None = None,
    gear_ratio: float | None = None,
    efficiency_ratio: float | None = None,
    motor_count: int = 1,
) -> Result:
    """Speed, current and stall margin of a DC motor holding or driving a load torque.

    Inputs:
    load_torque_Nm: torque the mechanism needs at the output (after any external reduction)
    safety_factor: required stall torque / load torque (the repo's default motor margin, load at most 30% of stall, is 3.33)
    motor: motor name from the data (or stall_torque_Nm and free_speed_rpm)
    stall_torque_Nm: stall torque at the output shaft at 12 V
    free_speed_rpm: free speed at 12 V
    stall_current_A: stall current
    free_current_A: free current
    voltage_V: battery voltage under load
    gear_ratio: external reduction (driven/driver)
    efficiency_ratio: efficiency of the external reduction (required with gear_ratio)
    motor_count: identical motors sharing the load
    """
    tl = load("load_torque_Nm", load_torque_Nm)
    req = required_sf(safety_factor)
    r = Result(formula="w = w_f (1 - tau/tau_s); I = I_f + (tau/tau_s)(I_s - I_f)")
    p = _motor_params(
        motor,
        stall_torque_Nm,
        free_speed_rpm,
        stall_current_A,
        free_current_A,
        voltage_V,
        gear_ratio,
        efficiency_ratio,
        motor_count,
        r,
    )
    ts = p["stall_torque_Nm"]
    frac = tl / ts
    speed = p["free_speed_rpm"] * max(0.0, 1 - frac)
    r.values = {
        "stall_torque_Nm": ts,
        "load_fraction_of_stall_ratio": frac,
        "speed_rpm": speed,
        "power_W": tl * speed * RPM_TO_RAD_S,
    }
    r.checks.append(Check("load_torque", "Nm", tl, ts, req, p["source"]))
    if p["stall_current_A"] is not None and p["free_current_A"] is not None:
        cur = p["free_current_A"] + min(frac, 1.0) * (p["stall_current_A"] - p["free_current_A"])
        r.values["current_per_motor_A"] = cur
        hub = data("motors")["hub_limits"]
        r.checks.append(
            Check(
                "current_per_motor",
                "A",
                cur,
                float(hub["motor_port_continuous_A"]),
                1.0,
                hub["source"],
            )
        )
    else:
        r.unknowns.append("current: stall or free current not published for this motor")
    r.assumptions += [
        "steady state on the motor line; no thermal model (no vendor continuous rating found)",
    ]
    if frac >= 1:
        r.warnings.append("the load is at or above stall torque: the motor will not move it")
    return r


def _servo_row(servo: str, voltage: float) -> tuple[dict[str, Any] | None, dict[str, Any], str]:
    db = data("motors")["servos"]
    if servo not in db:
        raise JigError("unknown_name", f"servo {servo!r} not in the data", options=sorted(db))
    s = db[servo]
    rows = sorted(s["rows"], key=lambda row: row["voltage_V"])
    below = [row for row in rows if row["voltage_V"] <= voltage + 1e-9]
    if not below:
        return (
            None,
            s,
            (
                f"{s['name']} is rated only at {', '.join(str(x['voltage_V']) for x in rows)} V; "
                f"no rating at or below {voltage:g} V"
            ),
        )
    return below[-1], s, ""


@calc("servo_check", "motors")
def servo_check(
    *, servo: str, voltage_V: float, load_torque_Nm: float, safety_factor: float
) -> Result:
    """Servo stall torque at the voltage it really gets, against the load torque.

    Inputs:
    servo: servo name from the data
    voltage_V: supply voltage at the servo (a hub servo port gives 5 V typical)
    load_torque_Nm: torque the servo must hold or drive
    safety_factor: required stall torque / load (repo default: load at most 40% of stall, 2.5)
    """
    v = positive("voltage_V", voltage_V)
    tl = load("load_torque_Nm", load_torque_Nm)
    req = required_sf(safety_factor)
    row, s, why = _servo_row(servo, v)
    r = Result(formula="stall torque at the highest rated voltage not above the supply")
    hub = data("motors")["hub_limits"]
    if row is None:
        r.checks.append(Check("load_torque", "Nm", tl, None, req, s["source"], unknown_reason=why))
        r.unknowns.append(why)
        return r
    ts = row["stall_torque_kgcm"] * KGCM_TO_NM
    free_rad_s = (math.pi / 3) / row["s_per_60deg"]
    r.values = {
        "rated_voltage_V": row["voltage_V"],
        "stall_torque_Nm": ts,
        "free_speed_rpm": free_rad_s / RPM_TO_RAD_S,
        "stall_current_A": row["stall_current_A"],
        "peak_power_W": 0.25 * ts * free_rad_s,
    }
    r.checks.append(Check("load_torque", "Nm", tl, ts, req, s["source"]))
    if row["voltage_V"] < v:
        r.assumptions.append(
            f"no rating at {v:g} V: the {row['voltage_V']:g} V row is used (cautious)"
        )
    r.assumptions.append("servos are rated for intermittent duty (FTC tech tip); no thermal model")
    if row["stall_current_A"] > hub["servo_pair_current_A"]:
        r.warnings.append(
            f"stall current {row['stall_current_A']:g} A exceeds a hub servo port pair's "
            f"{hub['servo_pair_current_A']:g} A: use a servo power module or never stall it"
        )
    return r


@calc("motor_table", "motors")
def motor_table() -> Result:
    """The motors and servos in the data with their ratings in N·m and rpm.

    Inputs:
    """
    r = Result(formula="vendor ratings; 1 kg·cm = 0.0980665 N·m")
    out = {}
    for name in sorted(data("motors")["motors"]):
        m = motor_rating(name)
        out[name] = {
            "stall_torque_Nm": m["stall_torque_Nm"],
            "free_speed_rpm": m["free_speed_rpm"],
            "stall_current_A": m["stall_current_A"],
        }
    servos = {}
    for name, s in sorted(data("motors")["servos"].items()):
        servos[name] = {
            f"{row['voltage_V']:g}V": {
                "stall_torque_Nm": row["stall_torque_kgcm"] * KGCM_TO_NM,
                "s_per_60deg": row["s_per_60deg"],
                "stall_current_A": row["stall_current_A"],
            }
            for row in s["rows"]
        }
    r.values = {"motors": out, "servos": servos}
    r.assumptions.append("motor values at 12 V at the output shaft")
    return r
