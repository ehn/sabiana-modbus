# sabiana-modbus

An asynchronous Python library to read and control **Sabiana fan coils fitted
with an MB or MB-S board** (Carisma CRC, CRSL, Coanda, SkyStar, Carisma Fly
and others) over Modbus RTU, directly or through a Modbus TCP gateway.

It is built on [modbus-connection](https://github.com/home-assistant-libs/modbus-connection)
and is the device library behind the `sabiana_modbus` Home Assistant
integration. It holds no connection of its own: it takes a `ModbusUnit`.

## Scope

- Monitoring: probe temperatures (T1, T2, T3), machine state, season, fan
  speed, relays, inputs, alarms and running-time counters.
- Control: on/off, mode (summer, winter, fan only, automatic), fan speed, and
  the summer and winter set points.
- A subset of the machine parameters that matter to a fan coil without an
  ECM motor or electric heater.

The register map follows Sabiana's protocol document *modbus sabiana MB EXT*
(rev. 14), section "MODBUS Data - Cassette and Fancoil".

It has been tested on Carisma CRC 44+1 IV-IO units: 2-pipe, 3-speed fan, MB-S
board with firmware 0.62 and 0.63, over a Modbus TCP gateway. EC motors,
4-pipe units and automatic mode, electric heaters, fan-only regulation (DIP 2)
and the T2 probe follow the document but are untested.

## Usage

```python
from modbus_connection import ModbusTcpParams
from modbus_connection.pymodbus import PymodbusConnection
from sabiana_modbus import FanCoil, FanSpeed, Mode

connection = PymodbusConnection(ModbusTcpParams(host="192.0.2.10"))
fan_coil = FanCoil(connection.for_unit(1))

await fan_coil.async_update()
print(fan_coil.identity.firmware, fan_coil.mode, fan_coil.room_temperature)

await fan_coil.async_set_mode(Mode.WINTER)
await fan_coil.async_set_fan_speed(FanSpeed.AUTO)
await fan_coil.async_set_target_temperature(21.5)
await fan_coil.async_turn_on()
```

## Things the board does that the protocol document does not say

- A read may span at most 72 registers; the library reads in blocks of 64.
- A read that touches a write-only register (0x1057-0x1059, 0x1076,
  0x1100-0x1107) is refused, so those are never read.
- A room temperature supplied over Modbus (0x106F-0x1070) is stored, but
  boards with firmware 0.62 and 0.63 keep regulating on their T1 probe. The
  library therefore reads those registers and does not write them.
- Sabiana's documents disagree on DIP 7 (0x100B): the protocol document has 1
  mean that the electric heater goes by T1, the MB manual (4050530) that it
  goes by T2. `electric_heater_on_t1` follows the protocol document, untested.
- Sabiana's distributor reports that the board switches the unit off when
  the Modbus master stops polling. Poll regularly.

## Development

```sh
uv sync
uv run pytest
uv run ruff check && uv run ruff format --check
uv run mypy src tests
```

## License

Apache-2.0
