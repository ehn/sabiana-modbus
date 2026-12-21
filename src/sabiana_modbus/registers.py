"""The fan coil register map, one component per section of the protocol.

Addresses and value ranges are from "MODBUS Data - Cassette and Fancoil" in
Sabiana's protocol document (modbus sabiana MB EXT, rev. 14).
"""

from __future__ import annotations

from modbus_connection.model import Component, raw_register

from .const import (
    EC_MOTOR_BOARDS,
    FAN_COIL_BOARDS,
    MAX_READ_SPAN,
    MAX_TEMPERATURE,
    MIN_TEMPERATURE,
    READABLE_RANGES,
    BoardType,
    FanSpeed,
    Mode,
    Season,
)
from .fields import choice, flag, seconds, temperature, tenths, whole

SET_POINT_BOUNDS = (MIN_TEMPERATURE, MAX_TEMPERATURE)


class SabianaComponent(Component):
    """A block of the board's holding registers."""

    register_space = "holding"
    register_ranges = READABLE_RANGES
    max_span = MAX_READ_SPAN


class Identity(SabianaComponent):
    """Board type and firmware release (0x1000-0x1001)."""

    board_type = choice(0x1000, BoardType)
    firmware_release = raw_register(0x1001)

    @property
    def firmware(self) -> str | None:
        """The firmware release as Sabiana writes it, e.g. ``0.63``."""
        if self.firmware_release is None:
            return None
        major, minor = divmod(self.firmware_release, 0x100)
        return f"{major}.{minor:02d}"

    @property
    def is_fan_coil(self) -> bool:
        """Whether the board drives a fan coil, as opposed to a cassette."""
        return self.board_type in FAN_COIL_BOARDS

    @property
    def has_ec_motor(self) -> bool:
        """Whether the board drives an EC motor over 0-10 V, not fan relays."""
        return self.board_type in EC_MOTOR_BOARDS


class Configuration(SabianaComponent):
    """The CONFIGURATION DIP switches (0x1005-0x100E), read at power-on."""

    four_pipe = flag(0x1005)
    fan_only_thermoregulation = flag(0x1006)
    t3_enabled = flag(0x1007)
    t3_in_both_seasons = flag(0x1008)
    continuous_ventilation_off = flag(0x1009)
    electric_heater = flag(0x100A)
    electric_heater_on_t1 = flag(0x100B)
    relay_7_is_condensation_alarm = flag(0x100C)
    in1_is_season = flag(0x100D)
    slave = flag(0x100E)


class Status(SabianaComponent):
    """Probe temperatures, machine state, relays, inputs and alarms."""

    # Probes (0x1002-0x1004). T1 is the return-air probe, T2 the optional
    # change-over probe on the coil, T3 the minimum-temperature probe.
    t1 = temperature(0x1002)
    t2 = temperature(0x1003)
    t3 = temperature(0x1004)

    # Machine state (0x100F-0x101B).
    on = flag(0x100F)
    fan_only = flag(0x1010)
    auto = flag(0x1011)
    in_dead_zone = flag(0x1012)
    season = choice(0x1013, Season)
    t2_found = flag(0x1014)
    thermoregulation_requested = flag(0x1015)
    electric_heater_on = flag(0x1016)
    automatic_ventilation = flag(0x1017)
    ventilation_stopped = flag(0x1018)
    fan_min = flag(0x1019)
    fan_med = flag(0x101A)
    fan_max = flag(0x101B)

    # Relays (0x101C-0x1022). What relays 4-7 drive depends on the DIPs: hot
    # and cold valve or heater, pump or IAQ, condensation alarm or machine on.
    relay_1 = flag(0x101C)
    relay_2 = flag(0x101D)
    relay_3 = flag(0x101E)
    relay_4 = flag(0x101F)
    relay_5 = flag(0x1020)
    relay_6 = flag(0x1021)
    relay_7 = flag(0x1022)

    # Digital inputs (0x1023-0x1026): 1 means the contact is open.
    in2_open = flag(0x1023)
    in1_open = flag(0x1024)
    horizontal_contact_open = flag(0x1025)
    vertical_contact_open = flag(0x1026)

    analog_output = tenths(0x1027, unit="V")

    # Alarms (0x1028-0x102B).
    t1_fault = flag(0x1028)
    t2_fault = flag(0x1029)
    t3_fault = flag(0x102A)
    condensation_alarm = flag(0x102B)


class Parameters(SabianaComponent):
    """Machine parameters (0x102C-0x1056), kept by the board across power loss.

    Only the parameters that matter to a fan coil without an ECM motor or an
    electric heater are mapped.
    """

    probe_offset = temperature(0x102C, bounds=(-3.0, 3.0))
    summer_set_point = temperature(0x102D, bounds=SET_POINT_BOUNDS)
    winter_set_point = temperature(0x102E, bounds=SET_POINT_BOUNDS)
    t3_fan_on_heating = temperature(0x1032, bounds=(30.0, 40.0))
    t3_fan_on_cooling = temperature(0x1033, bounds=(10.0, 25.0))
    t3_hysteresis = temperature(0x1034, bounds=(2.0, 8.0))
    antistratification_off_time = whole(0x1035, unit="min", bounds=(5, 13))
    antistratification_on_time = whole(0x1036, unit="s", bounds=(30, 120))
    post_ventilation_time = whole(0x1037, unit="s", bounds=(5, 240))
    thermoregulation_hysteresis = temperature(0x1038, bounds=(0.5, 2.0))
    dead_zone_center = temperature(0x1039, bounds=(18.0, 30.0))
    dead_zone_range = temperature(0x103A, bounds=(1.0, 6.0))
    summer_set_point_min = temperature(0x1047, bounds=SET_POINT_BOUNDS)
    summer_set_point_max = temperature(0x1048, bounds=SET_POINT_BOUNDS)
    winter_set_point_min = temperature(0x1049, bounds=SET_POINT_BOUNDS)
    winter_set_point_max = temperature(0x104A, bounds=SET_POINT_BOUNDS)
    antifreeze_temperature = temperature(0x1052, bounds=(4.0, 8.0))
    antifreeze = flag(0x1055, writable=True)


class Counters(SabianaComponent):
    """Running-time counters in seconds (0x105A-0x106B)."""

    powered = seconds(0x105A)
    fan_min = seconds(0x105C)
    fan_med = seconds(0x105E)
    fan_max = seconds(0x1060)
    on = seconds(0x1064)
    relay_4 = seconds(0x1066)
    relay_5 = seconds(0x1068)
    relay_6 = seconds(0x106A)


class Ambient(SabianaComponent):
    """Room temperature supplied over Modbus instead of T1 (0x106F-0x1070).

    Read-only here, although the protocol document has both writable: boards
    with firmware 0.62 and 0.63 store the values but keep regulating on T1.
    """

    from_modbus = flag(0x106F)
    temperature = temperature(0x1070)


class Commands(SabianaComponent):
    """Write-only commands (0x1057-0x1059); never read."""

    on = flag(0x1057, writable=True)
    mode = choice(0x1058, Mode, writable=True)
    fan_speed = choice(0x1059, FanSpeed, writable=True)
