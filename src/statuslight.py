"""Statuslyset (NeoPixel) med fargene fra Adafruits PortalBase, dempet. Sone 3.

Fargene er de samme som i adafruit_portalbase/network.py, biblioteket bak PyPortal og MagTag:
blå kobler til, oransje henter, grønn data mottatt, turkis laster ned, rød feil.
En farge står riktig også mens kortet venter på nettet, når animasjoner fryser.
Lyset er av når alt går som det skal, og dempet så det ikke lyser opp et mørkt rom.

Virker både i CircuitPython og CPython (uten lys), slik at den kan testes på PC-en.
"""

import time

# (rød, grønn, blå) fra PortalBase.
COLORS = {
    "connecting": (0, 0, 100),
    "fetching": (150, 100, 0),
    "received": (0, 100, 0),
    "downloading": (0, 100, 100),
    "error": (100, 0, 0),
    "off": (0, 0, 0),
}
DIM = 0.1
RECEIVED_S = 2


def scaled(state, dim=DIM):
    """(rød, grønn, blå) for lyset, dempet. Ukjent tilstand gir av."""
    return tuple(int(round(c * dim)) for c in COLORS.get(state, COLORS["off"]))


class Light:
    """Feiler aldri: uten lys på kortet, eller ved feil, blir alt bare stille."""

    def __init__(self):
        self.state = "off"
        self._off_at = None
        self._pin = None
        try:
            import board
            import digitalio

            power = digitalio.DigitalInOut(board.NEOPIXEL_POWER)
            power.switch_to_output(value=True)
            self._power = power
            pin = digitalio.DigitalInOut(board.NEOPIXEL)
            pin.switch_to_output()
            self._pin = pin
        except Exception as exc:
            print("statuslys utilgjengelig:", repr(exc))
        self._write("off")

    def _write(self, state):
        if self._pin is None:
            return
        try:
            import neopixel_write

            red, green, blue = scaled(state)
            neopixel_write.neopixel_write(self._pin, bytearray((green, red, blue)))
        except Exception as exc:
            print("statuslys feilet:", repr(exc))
            self._pin = None

    def set(self, state):
        """Setter lyset. «received» slukkes av seg selv etter noen sekunder (se tick)."""
        self._off_at = time.monotonic() + RECEIVED_S if state == "received" else None
        if state != self.state:
            self.state = state
            self._write(state)

    def tick(self):
        """Kalles jevnlig fra ventesløyfa."""
        if self._off_at is not None and time.monotonic() >= self._off_at:
            self.set("off")
