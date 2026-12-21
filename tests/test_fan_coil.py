"""Tests for the ``FanCoil`` device."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from sabiana_modbus import (
    BoardType,
    FanCoil,
    FanSpeed,
    Identity,
    Mode,
    OutOfRangeError,
    Season,
    UnsupportedBoardError,
)
from sabiana_modbus.const import MAX_READ_SPAN, READABLE_RANGES

if TYPE_CHECKING:
    from modbus_connection.mock import MockModbusUnit, WriteEvent


def _record_writes(board: MockModbusUnit) -> list[WriteEvent]:
    writes: list[WriteEvent] = []
    board.on_write(writes.append)
    return writes


async def test_reads_identity_and_configuration(fan_coil: FanCoil) -> None:
    assert fan_coil.identity.board_type is BoardType.FAN_COIL
    assert fan_coil.identity.firmware == "0.63"
    assert fan_coil.configuration.four_pipe is False
    assert fan_coil.configuration.continuous_ventilation_off is True
    assert fan_coil.configuration.slave is True


async def test_reads_state(fan_coil: FanCoil) -> None:
    status = fan_coil.status
    assert status.on is False
    assert status.season is Season.SUMMER
    assert status.t1 == -26.6
    assert status.t3 == 24.8
    assert status.t1_fault is True
    assert status.analog_output == 0.2
    assert fan_coil.mode is Mode.SUMMER
    assert fan_coil.fan_speed is FanSpeed.AUTO
    assert fan_coil.target_temperature == 25.0
    assert fan_coil.set_point(Season.WINTER) == 20.0
    assert fan_coil.set_point_range(Season.SUMMER) == (10.0, 30.0)
    assert fan_coil.counters.powered == 52 * 0x10000 + 53137
    assert fan_coil.ambient.from_modbus is False
    assert fan_coil.ambient.temperature == 25.0


async def test_reads_stay_inside_readable_ranges(board: MockModbusUnit) -> None:
    await FanCoil(board).async_update()

    assert board.read_events
    for event in board.read_events:
        last = event.address + event.count - 1
        assert event.count <= MAX_READ_SPAN
        assert any(
            low <= event.address and last <= high for low, high in READABLE_RANGES
        )


async def test_setup_runs_once(board: MockModbusUnit) -> None:
    fan_coil = FanCoil(board)
    await fan_coil.async_update()
    board.holding[0x1001] = 0x0040
    await fan_coil.async_update()

    assert fan_coil.identity.firmware == "0.63"


async def test_rejects_other_boards(board: MockModbusUnit) -> None:
    board.holding[0x1000] = BoardType.CASSETTE

    with pytest.raises(UnsupportedBoardError):
        await FanCoil(board).async_update()


async def test_firmware_unknown_before_update(board: MockModbusUnit) -> None:
    assert FanCoil(board).identity.firmware is None


@pytest.mark.parametrize(
    ("flags", "mode"),
    [
        ({0x1010: 1}, Mode.FAN_ONLY),
        ({0x1011: 1}, Mode.AUTO),
        ({0x1013: 1}, Mode.WINTER),
    ],
)
async def test_mode(board: MockModbusUnit, flags: dict[int, int], mode: Mode) -> None:
    board.holding.update(flags)
    fan_coil = FanCoil(board)
    await fan_coil.async_update()

    assert fan_coil.mode is mode


@pytest.mark.parametrize(
    ("registers", "running"),
    [
        ({}, False),
        ({0x101D: 1}, True),
        ({0x1000: 0x5003}, False),  # The idle board reports 0.2 V.
        ({0x1000: 0x5003, 0x1027: 10}, True),
    ],
)
async def test_fan_running(
    board: MockModbusUnit, registers: dict[int, int], *, running: bool
) -> None:
    board.holding.update(registers)
    fan_coil = FanCoil(board)
    assert fan_coil.fan_running is None
    await fan_coil.identity.async_update()
    assert fan_coil.fan_running is None
    await fan_coil.async_update()

    assert fan_coil.fan_running is running


async def test_mode_unknown_before_update(board: MockModbusUnit) -> None:
    assert FanCoil(board).mode is None


@pytest.mark.parametrize(
    ("flags", "speed"),
    [
        ({0x1019: 1}, FanSpeed.MIN),
        ({0x101A: 1}, FanSpeed.MED),
        ({0x101B: 1}, FanSpeed.MAX),
        ({}, None),
    ],
)
async def test_fan_speed(
    board: MockModbusUnit, flags: dict[int, int], speed: FanSpeed | None
) -> None:
    board.holding.update({0x1017: 0, **flags})
    fan_coil = FanCoil(board)
    await fan_coil.async_update()

    assert fan_coil.fan_speed is speed


@pytest.mark.parametrize("from_modbus", [0, 1])
async def test_room_temperature_is_t1(board: MockModbusUnit, from_modbus: int) -> None:
    """A temperature supplied over Modbus is not what the board regulates on."""
    board.holding.update({0x1002: 219, 0x1028: 0, 0x106F: from_modbus, 0x1070: 280})
    fan_coil = FanCoil(board)
    await fan_coil.async_update()

    assert fan_coil.room_temperature == 21.9


async def test_room_temperature_unknown_with_t1_fault(fan_coil: FanCoil) -> None:
    assert fan_coil.room_temperature is None


async def test_set_point_unknown_without_season(board: MockModbusUnit) -> None:
    fan_coil = FanCoil(board)

    assert fan_coil.target_temperature is None
    assert fan_coil.set_point_range(Season.WINTER) is None


@pytest.mark.parametrize(
    ("command", "address", "value"),
    [
        (lambda fc: fc.async_turn_on(), 0x1057, 1),
        (lambda fc: fc.async_turn_off(), 0x1057, 0),
        (lambda fc: fc.async_set_mode(Mode.WINTER), 0x1058, 1),
        (lambda fc: fc.async_set_fan_speed(FanSpeed.MED), 0x1059, 2),
    ],
)
async def test_commands(
    fan_coil: FanCoil, board: MockModbusUnit, command: object, address: int, value: int
) -> None:
    writes = _record_writes(board)

    await command(fan_coil)  # type: ignore[operator]

    assert [(w.address, w.values) for w in writes] == [(address, [value])]


@pytest.mark.parametrize(
    ("season", "address"), [(None, 0x102D), (Season.WINTER, 0x102E)]
)
async def test_set_target_temperature(
    fan_coil: FanCoil, board: MockModbusUnit, season: Season | None, address: int
) -> None:
    writes = _record_writes(board)

    await fan_coil.async_set_target_temperature(21.5, season)

    assert [(w.address, w.values) for w in writes] == [(address, [215])]


async def test_set_target_temperature_outside_board_limits(
    fan_coil: FanCoil, board: MockModbusUnit
) -> None:
    board.holding[0x1048] = 260
    await fan_coil.async_update()

    with pytest.raises(OutOfRangeError):
        await fan_coil.async_set_target_temperature(27.0)


async def test_set_target_temperature_needs_a_season(board: MockModbusUnit) -> None:
    with pytest.raises(OutOfRangeError):
        await FanCoil(board).async_set_target_temperature(21.0)


async def test_set_target_temperature_without_limits(board: MockModbusUnit) -> None:
    writes = _record_writes(board)

    await FanCoil(board).async_set_target_temperature(21.0, Season.SUMMER)

    assert [(w.address, w.values) for w in writes] == [(0x102D, [210])]


async def test_parameter_bounds_are_enforced(fan_coil: FanCoil) -> None:
    with pytest.raises(OutOfRangeError):
        await fan_coil.parameters.write("post_ventilation_time", 300)


@pytest.mark.parametrize(
    ("board_type", "expected"),
    [(0x5002, True), (0x5003, True), (0x5000, False), (0x5001, False)],
)
async def test_identity_is_fan_coil(
    board: MockModbusUnit, board_type: int, *, expected: bool
) -> None:
    board.holding[0x1000] = board_type
    identity = Identity(board)
    await identity.async_update()

    assert identity.is_fan_coil is expected


@pytest.mark.parametrize(
    ("board_type", "expected"),
    [(0x5002, False), (0x5003, True), (0x5000, False), (0x5001, True)],
)
async def test_identity_has_ec_motor(
    board: MockModbusUnit, board_type: int, *, expected: bool
) -> None:
    board.holding[0x1000] = board_type
    identity = Identity(board)
    await identity.async_update()

    assert identity.has_ec_motor is expected
