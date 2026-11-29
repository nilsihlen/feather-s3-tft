"""Livstegn og krasjlogg. Sone 0: endres bare over USB, fordi safemode.py er avhengig av den.

app.py skriver et livstegn i RTC-minnet (`alarm.sleep_memory`) hver runde. Det minnet
overlever en omstart uten strømbrudd, også et krasj. Havner kortet i safe mode, leser
safemode.py livstegnet og skriver en linje i krasjloggen før kortet startes på nytt. Da vet
vi hvor lenge kortet gikk, når det skjedde og hvordan minnet så ut rett før.

Virker både i CircuitPython og CPython, slik at den kan testes på PC-en.
"""

import struct

LOG = "/safemode.txt"
KEEP_LINES = 20

# magi, oppetid i s, portalens epoketid, ledig Python-minne, største blokk og ledig
# i minnet som wifi og TLS bruker (ESP-IDF).
_FORMAT = "<HIIIII"
_MAGIC = 0xBEA7
SIZE = struct.calcsize(_FORMAT)
_FIELDS = ("uptime_s", "epoch", "gc_free", "idf_block", "idf_free")


def write(memory, uptime_s, epoch, gc_free, idf_block, idf_free):
    values = [int(v or 0) & 0xFFFFFFFF for v in (uptime_s, epoch, gc_free, idf_block, idf_free)]
    memory[0:SIZE] = struct.pack(_FORMAT, _MAGIC, *values)


def read(memory):
    """Siste livstegn som en dict, eller None når det ikke finnes."""
    try:
        values = struct.unpack(_FORMAT, bytes(memory[0:SIZE]))
    except (ValueError, struct.error):
        return None
    if values[0] != _MAGIC:
        return None
    return dict(zip(_FIELDS, values[1:]))


def clear(memory):
    memory[0:2] = b"\x00\x00"


def duration(seconds):
    """Oppetid lesbart på skjermen: «3 d 4 t», «5 t 12 min», «42 min»."""
    seconds = int(seconds)
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return "%d d %d t" % (days, hours)
    if hours:
        return "%d t %d min" % (hours, minutes)
    return "%d min" % minutes


def log_line(reason, beat):
    """Én linje i krasjloggen: grunnen og livstegnet rett før."""
    if beat is None:
        return "%s ingen livstegn" % reason
    return "%s oppetid=%s epoke=%d gc_ledig=%d idf_blokk=%d idf_ledig=%d" % (
        reason, duration(beat["uptime_s"]), beat["epoch"], beat["gc_free"],
        beat["idf_block"], beat["idf_free"],
    )


def append(lines, line):
    """Legger til en linje og beholder de siste KEEP_LINES, så fila aldri vokser."""
    return (list(lines) + [line])[-KEEP_LINES:]


def last_crash(text):
    """(antall, siste linje) fra krasjloggen, eller (0, None) når den er tom."""
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return 0, None
    return len(lines), lines[-1]
