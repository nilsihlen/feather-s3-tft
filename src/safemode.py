"""Kjøres av CircuitPython i stedet for boot.py og code.py når kortet havner i safe mode.

Uten denne fila blir kortet stående med feilteksten til noen trykker RST. Det skjedde
29.11.2026 etter flere døgn i drift: «Hard fault: memory access or instruction error».
Her skrives grunnen og siste livstegn i /safemode.txt, og så startes kortet på nytt.
En ødelagt versjon som krasjer hver gang, rulles tilbake av boot.py etter tre starter.

Sone 0: endres bare over USB. Feil her skal aldri hindre omstarten.
"""

import time

import microcontroller
import supervisor

PAUSE_S = 5

reason = supervisor.runtime.safe_mode_reason
reasons = supervisor.SafeModeReason
# USER: noen ba om safe mode med vilje for å reparere. NO_CIRCUITPY: disken mangler, og en
# omstart hjelper ikke. Da blir kortet stående.
stay = reason in (reasons.USER, reasons.NO_CIRCUITPY)
print("safe mode:", reason, "- blir stående" if stay else "- starter på nytt")

if not stay:
    try:
        import alarm
        import storage

        import heartbeat

        name = str(reason).split(".")[-1]
        line = heartbeat.log_line(name, heartbeat.read(alarm.sleep_memory))
        heartbeat.clear(alarm.sleep_memory)
        try:
            with open(heartbeat.LOG) as log:
                lines = log.read().splitlines()
        except OSError:
            lines = []
        storage.remount("/", readonly=False)
        try:
            with open(heartbeat.LOG, "w") as log:
                log.write("\n".join(heartbeat.append(lines, line)) + "\n")
        finally:
            storage.remount("/", readonly=True)
        print("logget:", line)
    except Exception as exc:
        print("logg feilet:", repr(exc))
    time.sleep(PAUSE_S)
    microcontroller.reset()
