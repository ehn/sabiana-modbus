"""Read and control Sabiana fan coils fitted with an MB/MB-S board over Modbus.

Construct ``FanCoil(unit)`` with a ``modbus_connection.ModbusUnit``, call
``await fan_coil.async_update()``, then read ``fan_coil.status``,
``fan_coil.parameters`` and the derived properties such as
``fan_coil.mode`` and ``fan_coil.room_temperature``.
"""

from .const import (
    MAX_TEMPERATURE,
    MIN_TEMPERATURE,
    BoardType,
    FanSpeed,
    Mode,
    Season,
)
from .exceptions import OutOfRangeError, SabianaError, UnsupportedBoardError
from .fan_coil import FanCoil
from .registers import (
    Ambient,
    Configuration,
    Counters,
    Identity,
    Parameters,
    Status,
)

__all__ = [
    "MAX_TEMPERATURE",
    "MIN_TEMPERATURE",
    "Ambient",
    "BoardType",
    "Configuration",
    "Counters",
    "FanCoil",
    "FanSpeed",
    "Identity",
    "Mode",
    "OutOfRangeError",
    "Parameters",
    "SabianaError",
    "Season",
    "Status",
    "UnsupportedBoardError",
]
