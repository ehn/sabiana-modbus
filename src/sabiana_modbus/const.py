"""Enumerations and limits from Sabiana's Modbus protocol document (rev. 14)."""

from __future__ import annotations

from enum import IntEnum


class BoardType(IntEnum):
    """The controller model reported in register 0x1000."""

    CASSETTE = 0x5000
    CASSETTE_ECM = 0x5001
    FAN_COIL = 0x5002
    FAN_COIL_ECM = 0x5003


FAN_COIL_BOARDS = frozenset({BoardType.FAN_COIL, BoardType.FAN_COIL_ECM})
EC_MOTOR_BOARDS = frozenset({BoardType.CASSETTE_ECM, BoardType.FAN_COIL_ECM})


class Season(IntEnum):
    """The season the board is running in (register 0x1013)."""

    SUMMER = 0
    WINTER = 1


class Mode(IntEnum):
    """The operating mode written to register 0x1058."""

    SUMMER = 0
    WINTER = 1
    FAN_ONLY = 2
    AUTO = 3


class FanSpeed(IntEnum):
    """The fan speed written to register 0x1059."""

    AUTO = 0
    MIN = 1
    MED = 2
    MAX = 3


# The widest set-point range the protocol allows; the board's own limits
# (registers 0x1047-0x104A) narrow it further.
MIN_TEMPERATURE = 10.0
MAX_TEMPERATURE = 30.0

# The lowest voltage an EC motor's minimum speed can be set to (0x103C). A fan
# at rest is not at zero: boards have been seen to report 0.2 V then.
MIN_FAN_VOLTAGE = 1.0

# The board answers a read of at most 72 registers (measured on MB-S firmware
# 0.62 and 0.63); stay below it.
MAX_READ_SPAN = 64

# Registers the board answers a read for. The rest of 0x1000-0x1078 is
# write-only (commands at 0x1057-0x1059, parameter reset at 0x1076) and a read
# touching them is refused with an illegal-address exception.
READABLE_RANGES: tuple[tuple[int, int], ...] = (
    (0x1000, 0x1056),
    (0x105A, 0x1075),
    (0x1077, 0x1078),
)
