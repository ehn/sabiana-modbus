"""Field helpers for the register shapes Sabiana uses.

Every Sabiana value is a holding register. Temperatures and voltages are
fixed-point with one decimal, flags are 0/1, and counters are unsigned 32-bit
values over two registers with the high word first.
"""

from __future__ import annotations

from enum import IntEnum
from typing import Any

from modbus_connection.model import (
    NumberField,
    WriteValidator,
    boolean,
    enum,
    gauge,
    integer,
    uint32,
)

from .exceptions import OutOfRangeError

type Bounds = tuple[float, float]


def within(bounds: Bounds) -> WriteValidator:
    """Return a write validator that accepts values inside ``bounds``."""
    low, high = bounds

    def validate(value: Any) -> Any:
        if not low <= float(value) <= high:
            msg = f"{value} is outside {low}-{high}"
            raise OutOfRangeError(msg)
        return value

    return validate


def tenths(
    address: int, *, unit: str, bounds: Bounds | None = None
) -> NumberField[float]:
    """Return a signed value in tenths (°Cx10 or Vx10).

    Passing ``bounds`` makes the register writable within them.
    """
    return gauge(
        address,
        0.1,
        signed=True,
        unit=unit,
        writable=within(bounds) if bounds else False,
    )


def temperature(address: int, *, bounds: Bounds | None = None) -> NumberField[float]:
    """Return a temperature in °C, sent as °Cx10."""
    return tenths(address, unit="°C", bounds=bounds)


def whole(
    address: int, *, unit: str | None = None, bounds: Bounds | None = None
) -> NumberField[int]:
    """Return an unscaled signed integer such as minutes or seconds."""
    return integer(address, unit=unit, writable=within(bounds) if bounds else False)


def flag(address: int, *, writable: bool = False) -> NumberField[bool]:
    """Return a 0/1 register as ``bool``."""
    return boolean(address, writable=writable)


def choice[E: IntEnum](
    address: int, enum_type: type[E], *, writable: bool = False
) -> NumberField[E]:
    """Return a register holding one of ``enum_type``'s values."""
    return enum(address, enum_type, writable=writable)


def seconds(address: int) -> NumberField[int]:
    """Return a running-time counter in seconds."""
    return uint32(address, unit="s")
