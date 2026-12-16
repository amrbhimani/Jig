"""Closed-form engineering calculations with stated assumptions (spec 6.4, "Physics tools").

Every calculation takes keyword-only, unit-suffixed inputs and returns a `Result` holding the
computed values, the checks (value, limit, safety factor, pass / borderline / fail / unknown),
the formula, the assumptions in plain words, warnings, unknowns and the echoed inputs.
Material and vendor numbers live in `jig/physics/data/*.json`, each with its source.

Public API (import from the submodule named):
    catalog.run(name, inputs) -> Result          run a calculation by name
    catalog.list_calcs() -> list                  names, groups and one-line summaries
    catalog.describe(name) -> dict                inputs with units, help and accepted names
    Result.to_dict() / _base.to_json_dict(r)      the compact JSON dict
    materials.strength(...) -> Strength           allowable stress of a printed plastic (TPU included) or metal
    materials.density(material) -> dict           the sheet's density, or None with the reason
    beams.section_props(section) -> dict          area, I, c of a section dict
    beams.beam, beams.section_*                   bending, shear, deflection; section properties
    fasteners.bolt_tension, bolt_shear, bolt_bearing_printed, insert_pullout,
        insert_torque_out, bolt_group
    shafts.shaft_torsion, hex_bore_printed, d_bore_printed, key_drive, bearing_load
    drives.belt_tension_from_torque, printed_belt_pretension, belt_pretension_vs_motor,
        belt_tooth_shear, gear_forces, lewis_bending, ratio_chain
    motors.motor_curve, motor_operating_point, servo_check, motor_table
    motion.inertia, arm_holding_torque, motion_profile, move_time, slide_force
    contact.sliding_friction, rolling_resistance, spring_force, elastic_band_force, fin_bending
    materials.printed_allowable, printed_stress_check

This file imports nothing so that `jig --help` stays fast; `jig.physics.catalog` loads all.
"""
