#!/usr/bin/env python3
"""
ARDMX Video — diagnòstic de la recepció DMX.

Escolta /dev/serial0 durant 5 segons i diu què hi arriba:
bytes en brut, BREAKs detectats (inici de trama) i errors de trama.

Ús:  python3 dmx_diag.py
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dmx_rx import obrir_port  # noqa: E402

SEGONS = 5

s = obrir_port()
print(f"Escoltant {SEGONS} s a /dev/serial0 (250000 baud, 8N2)...")
buf = bytearray()
t0 = time.monotonic()
while time.monotonic() - t0 < SEGONS:
    buf += s.read(4096)

# Amb PARMRK: BREAK = FF 00 00 ; error de trama = FF 00 X (X != 0) ; FF real = FF FF
breaks = errors = 0
i = 0
while i < len(buf) - 2:
    if buf[i] == 0xFF and buf[i + 1] == 0x00:
        if buf[i + 2] == 0x00:
            breaks += 1
        else:
            errors += 1
        i += 3
    elif buf[i] == 0xFF and buf[i + 1] == 0xFF:
        i += 2
    else:
        i += 1

print(f"Bytes rebuts:       {len(buf)}  ({len(buf) / SEGONS:.0f} per segon)")
print(f"BREAK detectats:    {breaks}  ({breaks / SEGONS:.1f} per segon)")
print(f"Errors de trama:    {errors}")
print("Primers 32 bytes:   " + " ".join(f"{b:02X}" for b in buf[:32]))
print()

if not buf:
    print("DIAGNÒSTIC: no arriba res a la Pi. És un problema de cablejat o del MAX3485.")
elif breaks == 0 and errors > len(buf) // 20:
    print("DIAGNÒSTIC: arriben bytes però gairebé tots amb error de trama.")
    print("Probablement D+ i D- estan invertits, o no hi ha GND comú.")
elif breaks == 0:
    print("DIAGNÒSTIC: arriben bytes però cap BREAK. El problema és la detecció d'inici de trama.")
else:
    print("DIAGNÒSTIC: arriben trames DMX. El problema és al script dmx_rx.py.")
