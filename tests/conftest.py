"""Shared fixtures: a mock unit holding a real board's registers."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from sabiana_modbus import FanCoil

if TYPE_CHECKING:
    from modbus_connection.mock import MockModbusUnit


def _block(start: int, *values: int) -> dict[int | str, int | bool]:
    return {start + offset: value for offset, value in enumerate(values)}


# Read from an MB-S board (firmware 0.63) on a Carisma CRC 44+1 IV-IO: 2-pipe,
# unit off, summer, T1 unplugged, DIP 5 and DIP 10 on.
SNAPSHOT: dict[int | str, int | bool] = {
    # Identity, probes, DIPs, machine state, relays, inputs, alarms.
    **_block(0x1000, 0x5002, 0x003F, 65270, 65316, 248),
    **_block(0x1005, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1),
    **_block(0x100F, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0),
    **_block(0x101C, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 2, 1, 0, 0, 0),
    # Parameters.
    **_block(0x102C, 0, 250, 200, 150, 300, 40, 300, 220, 50, 10, 60, 180, 7),
    **_block(0x1039, 220, 20, 15, 10, 50, 100, 10, 100, 35, 35, 30, 150, 60),
    **_block(0x1046, 3, 100, 300, 100, 300, 0, 0, 0, 0, 0, 10, 100, 50),
    **_block(0x1053, 50, 0, 1, 0),
    # Counters, then IAQ, IN2 reduction, ambient, T-MB/IR presence and clock.
    **_block(0x105A, 52, 53137, *[0] * 16),
    **_block(0x106C, 1, 0, 3, 0, 250, 0, 0, 0, 0, 0),
    **_block(0x1077, 0, 0),
}


@pytest.fixture
def board(mock_modbus_unit: MockModbusUnit) -> MockModbusUnit:
    """A mock unit loaded with ``SNAPSHOT``."""
    mock_modbus_unit.load_raw({"holding": SNAPSHOT})
    return mock_modbus_unit


@pytest.fixture
async def fan_coil(board: MockModbusUnit) -> FanCoil:
    """A ``FanCoil`` on ``board``, updated once."""
    device = FanCoil(board)
    await device.async_update()
    return device
