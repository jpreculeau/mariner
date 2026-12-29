"""What the Home application of an iPhone is shown of the printer.

Apart from ``homekit``, which loads this only once it is asked for: what it
stands on takes some twenty megabytes, on a computer that has little.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from mariner.vendor.pyhap import hap_protocol, hap_server
from mariner.vendor.pyhap.accessory import Accessory
from mariner.vendor.pyhap.accessory_driver import AccessoryDriver
from mariner.vendor.pyhap.const import CATEGORY_SENSOR

# It says there who pairs, and whatever a stranger sends it.
logging.getLogger("pyhap").setLevel(logging.ERROR)
logging.getLogger("pyhap.hap_handler").setLevel(logging.CRITICAL)


# How many can be there without having shown that they are paired, as each does
# for the moment it takes. What a stranger sends is kept until it is whole, in
# as many pieces as it comes in: far less than the megabyte that is let in
# otherwise, and far more than it takes to pair.
_STRANGERS_AT_MOST = 8
hap_protocol.MAX_REQUEST_BODY_SIZE = 16 * 1024
_TAKEN_WITHIN_SECS = 2.0


class _Connection(hap_protocol.HAPServerProtocol):
    """One that whoever is on the network can open, and say anything to: that
    is neither to be kept, nor to fill the journal, nor to take all the time."""

    def data_received(self, data: bytes) -> None:
        try:
            super().data_received(data)
        except Exception:
            # An address that is none, for one: asyncio would tell of it all.
            self._transport.abort()

    def _process_one_event(self) -> bool:
        # What was asked before the end is not answered any more.
        return not self._transport.is_closing() and bool(super()._process_one_event())

    def _process_response(self, response: Any) -> None:
        super()._process_response(response)
        # Who pairs waits for each answer, and each may take long to work out.
        if self.hap_crypto is None and self.conn.trailing_data[0]:
            self._transport.abort()

    def pause_writing(self) -> None:
        """Called by asyncio past half a megabyte of answers nobody took."""
        self._transport.abort()

    def close(self) -> None:
        super().close()
        if self._transport.get_write_buffer_size():
            # Else kept until they are taken, even after the end.
            self.loop.call_later(_TAKEN_WITHIN_SECS, self._transport.abort)


# The server makes one for each who comes.
hap_server.HAPServerProtocol = _Connection


class Driver(AccessoryDriver):
    def client_connected(self, client_addr: Any) -> None:
        """Beyond that many strangers, the one that came first has to go."""
        super().client_connected(client_addr)
        there: List[Any] = list(self.http_server.connections.values())
        strangers = [one for one in there if one.hap_crypto is None]
        for one in strangers[:-_STRANGERS_AT_MOST]:
            one.close()
            one.transport.abort()


class Printer(Accessory):
    """Two sensors: Home tells of a sensor on the phone, and can start
    automations from it. It has nothing for how far a print is."""

    category: int = CATEGORY_SENSOR

    def __init__(self, driver: Any, about: Dict[str, str]) -> None:
        super().__init__(driver, about["name"])
        self.set_info_service(
            about["version"], about["maker"], about["model"], about["serial"]
        )
        printing = self._sensor("OccupancySensor", about["printing"])
        self._printing: Any = printing.configure_char("OccupancyDetected", value=0)
        self._known: Any = printing.configure_char("StatusActive", value=False)
        needs = self._sensor("MotionSensor", about["needs_you"])
        self._needs_you: Any = needs.configure_char("MotionDetected", value=False)

    def _sensor(self, kind: str, name: str) -> Any:
        # The telephone names it after the second one, where there is one.
        names = ["Name", "ConfiguredName"]
        more = ["StatusActive"] if kind == "OccupancySensor" else []
        sensor = self.add_preload_service(kind, chars=names + more)
        for one in names:
            sensor.configure_char(one, value=name)
        return sensor

    def setup_message(self) -> None:
        """Nothing: the code is for the page alone, not for the journal."""

    def tell(self, printing: Optional[bool], needs_you: bool) -> None:
        """None while nobody knows whether it prints: that is said, and the
        sensor stays as it was. Going off would tell of the end of a print."""
        shown = self._printing.value if printing is None else int(printing)
        for sensor, value in (
            (self._printing, shown),
            (self._known, printing is not None),
            (self._needs_you, needs_you),
        ):
            if sensor.value != value:
                sensor.set_value(value)


def driver_for(address: str, port: int, kept_in: Path, loop: Any) -> Any:
    """What answers the telephones, heard at *address* alone."""
    return Driver(
        address=address,
        port=port,
        persist_file=str(kept_in),
        loop=loop,
        interface_choice=[address],
    )
