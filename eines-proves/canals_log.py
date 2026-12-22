#!/usr/bin/env python3
"""Anota cada canvi dels canals crus i del text de pantalla/so/efecte (estat.json del servei)."""
import json, sys, time
RUTA = "/run/ardmx-media-estat/estat.json"
segons = float(sys.argv[1]) if len(sys.argv) > 1 else 360
t0 = time.monotonic(); abans = None
while time.monotonic() - t0 < segons:
    try:
        with open(RUTA) as f:
            e = json.load(f)
    except (OSError, ValueError):
        time.sleep(0.05); continue
    ara = (tuple(e["crus"]), e["pantalla"], e["so"], e["efecte"])
    if ara != abans:
        canvi = [] if abans is None else [451 + i for i, (a, b) in enumerate(zip(abans[0], ara[0])) if a != b]
        print(f"{time.monotonic() - t0:7.2f} s  crus {list(ara[0])}  canals canviats {canvi}  "
              f"| pantalla: {e['pantalla']} | so: {e['so']} | efecte: {e['efecte']}", flush=True)
        abans = ara
    time.sleep(0.05)
