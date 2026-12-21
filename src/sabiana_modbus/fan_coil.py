"""The ``FanCoil`` device: a Sabiana fan coil behind an MB/MB-S board."""

from __future__ import annotations

from typing import TYPE_CHECKING

from modbus_connection.model import ComponentGroup, Device

from .const import MIN_FAN_VOLTAGE, FanSpeed, Mode, Season
from .exceptions import OutOfRangeError, UnsupportedBoardError
from .registers import (
    Ambient,
    Commands,
    Configuration,
    Counters,
    Identity,
    Parameters,
    Status,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

SEASON_MODES = {Season.SUMMER: Mode.SUMMER, Season.WINTER: Mode.WINTER}


class FanCoil(Device):
    """A Sabiana fan coil controlled over Modbus.

    Construct it with a ``modbus_connection.ModbusUnit``, call
    ``await fan_coil.async_update()``, then read its components (``status``,
    ``parameters``, ``counters``, ``ambient``) or the derived properties below.
    The first update also reads ``identity`` and ``configuration`` and raises
    ``UnsupportedBoardError`` if the unit is not a fan coil board.

    Writes do not update the cached values; call ``async_update()`` afterwards.
    """

    def __init__(self, unit: ModbusUnit) -> None:
        """Map the fan coil on ``unit``."""
        super().__init__(unit)
        self.identity = Identity(unit)
        self.configuration = Configuration(unit)
        self.status = Status(unit)
        self.parameters = Parameters(unit)
        self.counters = Counters(unit)
        self.ambient = Ambient(unit)
        self._commands = Commands(unit)
        self._static = ComponentGroup(unit, [self.identity, self.configuration])
        self._live = ComponentGroup(
            unit, [self.status, self.parameters, self.counters, self.ambient]
        )

    async def _async_setup(self) -> None:
        """Read what only changes at power-on and check the board type."""
        await self._static.async_update()
        if not self.identity.is_fan_coil:
            msg = f"Unit reports board type {self.identity.board_type!r}"
            raise UnsupportedBoardError(msg)

    async def async_update(self) -> None:
        """Refresh the state, parameters, counters and ambient settings."""
        await self.async_ensure_setup()
        await self._live.async_update()

    # -- derived state -------------------------------------------------------

    @property
    def mode(self) -> Mode | None:
        """The mode the board runs in, or ``None`` before the first update."""
        status = self.status
        if status.fan_only:
            return Mode.FAN_ONLY
        if status.auto:
            return Mode.AUTO
        return SEASON_MODES.get(status.season) if status.season is not None else None

    @property
    def fan_speed(self) -> FanSpeed | None:
        """The fan speed setting, or ``None`` if the board reports none."""
        status = self.status
        if status.automatic_ventilation:
            return FanSpeed.AUTO
        for speed, selected in (
            (FanSpeed.MAX, status.fan_max),
            (FanSpeed.MED, status.fan_med),
            (FanSpeed.MIN, status.fan_min),
        ):
            if selected:
                return speed
        return None

    @property
    def fan_running(self) -> bool | None:
        """Whether the fan turns, or ``None`` before the first update.

        An EC motor runs on the analog output, other motors on relays 1-3.
        """
        status = self.status
        if self.identity.has_ec_motor:
            voltage = status.analog_output
            return None if voltage is None else voltage >= MIN_FAN_VOLTAGE
        relays = (status.relay_1, status.relay_2, status.relay_3)
        return None if None in relays else any(relays)

    @property
    def room_temperature(self) -> float | None:
        """The temperature the board regulates on, or ``None`` if T1 is faulty.

        This is the T1 return-air probe, even while ``ambient.from_modbus`` is
        set: boards have been seen to go on regulating on T1 then.
        """
        return None if self.status.t1_fault else self.status.t1

    @property
    def target_temperature(self) -> float | None:
        """The set point for the season the board is running in."""
        return self.set_point(self.status.season)

    def set_point(self, season: Season | None) -> float | None:
        """Return the set point for ``season``."""
        if season is Season.SUMMER:
            return self.parameters.summer_set_point
        if season is Season.WINTER:
            return self.parameters.winter_set_point
        return None

    def set_point_range(self, season: Season) -> tuple[float, float] | None:
        """Return the board's own limits for ``season``'s set point."""
        parameters = self.parameters
        low, high = (
            (parameters.summer_set_point_min, parameters.summer_set_point_max)
            if season is Season.SUMMER
            else (parameters.winter_set_point_min, parameters.winter_set_point_max)
        )
        if low is None or high is None:
            return None
        return low, high

    # -- commands ------------------------------------------------------------

    async def async_turn_on(self) -> None:
        """Switch the fan coil on."""
        await self._commands.write("on", value=True)

    async def async_turn_off(self) -> None:
        """Switch the fan coil off."""
        await self._commands.write("on", value=False)

    async def async_set_mode(self, mode: Mode) -> None:
        """Select summer, winter, fan-only or automatic mode."""
        await self._commands.write("mode", mode)

    async def async_set_fan_speed(self, fan_speed: FanSpeed) -> None:
        """Select the fan speed."""
        await self._commands.write("fan_speed", fan_speed)

    async def async_set_target_temperature(
        self, temperature: float, season: Season | None = None
    ) -> None:
        """Write the set point for ``season``, by default the running season.

        Raises ``OutOfRangeError`` if ``temperature`` is outside the board's
        own limits for that season.
        """
        season = self.status.season if season is None else season
        if season is None:
            msg = "The season is unknown; update first or pass one"
            raise OutOfRangeError(msg)
        limits = self.set_point_range(season)
        if limits is not None and not limits[0] <= temperature <= limits[1]:
            msg = f"{temperature} °C is outside {limits[0]}-{limits[1]} °C"
            raise OutOfRangeError(msg)
        field = "summer_set_point" if season is Season.SUMMER else "winter_set_point"
        await self.parameters.write(field, temperature)
