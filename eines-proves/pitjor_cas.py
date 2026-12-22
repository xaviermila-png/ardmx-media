#!/usr/bin/env python3
"""Mesura de pitjor cas: memòria disponible, CPU de kswapd0 i imatges perdudes de l'mpv.

Ús: sudo python3 pitjor_cas.py SEGONS
Mostreja cada 0,5 s (mostrejar l'mpv més sovint li fa perdre imatges: 20 ms en feia perdre ~1/s). Els fosos els mesura el servei mateix (registre: «Fos d'imatge ...»). Les estadístiques de l'mpv es reinicien en cada fitxer nou:
quan un comptador baixa, se suma el valor nou sencer.
"""
import json
import os
import socket
import sys
import time

SOCOL = "/run/ardmx-media/mpv.sock"
PROPIETATS = ("frame-drop-count", "decoder-frame-drop-count", "vo-delayed-frame-count")
HZ = os.sysconf("SC_CLK_TCK")


def mem():
    valors = {}
    with open("/proc/meminfo") as f:
        for linia in f:
            clau, resta = linia.split(":", 1)
            valors[clau] = int(resta.split()[0]) // 1024
    return valors


def pid_de(nom):
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                with open(f"/proc/{pid}/comm") as f:
                    if f.read().strip() == nom:
                        return int(pid)
            except OSError:
                pass
    return None


def ticks(pid):
    with open(f"/proc/{pid}/stat") as f:
        camps = f.read().rsplit(")", 1)[1].split()
    return int(camps[11]) + int(camps[12])


def vmstat():
    valors = {}
    with open("/proc/vmstat") as f:
        for linia in f:
            clau, valor = linia.split()
            valors[clau] = int(valor)
    return valors


class Mpv:
    def __init__(self):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.settimeout(1)
        self.s.connect(SOCOL)
        self.buffer = b""
        self.n = 0

    def consulta(self, nom):
        self.n += 1
        self.s.sendall(json.dumps({"command": ["get_property", nom], "request_id": self.n}).encode() + b"\n")
        while True:
            while b"\n" not in self.buffer:
                self.buffer += self.s.recv(65536)
            linia, self.buffer = self.buffer.split(b"\n", 1)
            dada = json.loads(linia)
            if dada.get("request_id") == self.n:
                return dada.get("data")


def main():
    segons = float(sys.argv[1]) if len(sys.argv) > 1 else 300
    kswapd = pid_de("kswapd0")
    mpv = Mpv()
    total = {p: 0 for p in PROPIETATS}
    anterior = {p: mpv.consulta(p) or 0 for p in PROPIETATS}
    fitxer = mpv.consulta("filename")
    canvis = 0
    min_disp = 10 ** 9
    min_lliure = 10 ** 9
    max_swap = 0
    max_kswapd = 0.0
    suma_kswapd = 0.0
    mostres = 0
    v0 = vmstat()
    t_k = ticks(kswapd)
    t0 = time.monotonic()
    t_prev = t0
    seguent_informe = t0 + 30
    while time.monotonic() - t0 < segons:
        time.sleep(0.5)
        ara = time.monotonic()
        m = mem()
        min_disp = min(min_disp, m["MemAvailable"])
        min_lliure = min(min_lliure, m["MemFree"])
        max_swap = max(max_swap, m["SwapTotal"] - m["SwapFree"])
        tk = ticks(kswapd)
        cpu = 100.0 * (tk - t_k) / HZ / (ara - t_prev)
        t_k, t_prev = tk, ara
        max_kswapd = max(max_kswapd, cpu)
        suma_kswapd += cpu
        mostres += 1
        try:
            nou_fitxer = mpv.consulta("filename")
            for p in PROPIETATS:
                valor = mpv.consulta(p) or 0
                total[p] += valor - anterior[p] if valor >= anterior[p] else valor
                anterior[p] = valor
        except (OSError, ValueError):
            mpv = Mpv()
            nou_fitxer = None
        if nou_fitxer != fitxer:
            canvis += 1
            print(f"{ara - t0:6.1f} s  pantalla: {nou_fitxer}  disponible {m['MemAvailable']} MB", flush=True)
            fitxer = nou_fitxer
        if ara >= seguent_informe:
            print(f"{ara - t0:6.1f} s  mín. disponible {min_disp} MB  kswapd màx. {max_kswapd:.0f} %  "
                  f"perdudes {total['frame-drop-count']} (desc. {total['decoder-frame-drop-count']}, "
                  f"endarrerides {total['vo-delayed-frame-count']})", flush=True)
            seguent_informe += 30
    v1 = vmstat()
    durada = time.monotonic() - t0
    print("--- resum")
    print(f"durada {durada:.0f} s, canvis de fitxer a la pantalla {canvis}")
    print(f"memòria disponible mínima {min_disp} MB, lliure mínima {min_lliure} MB, intercanvi màxim {max_swap} MB")
    print(f"kswapd0: màxim {max_kswapd:.0f} %, mitjana {suma_kswapd / max(mostres, 1):.1f} %")
    print(f"imatges perdudes (vo) {total['frame-drop-count']}, perdudes pel descodificador "
          f"{total['decoder-frame-drop-count']}, endarrerides {total['vo-delayed-frame-count']}")
    print(f"intercanvi: entrades {(v1['pswpin'] - v0['pswpin']) * 4 // 1024} MB, sortides "
          f"{(v1['pswpout'] - v0['pswpout']) * 4 // 1024} MB; fallades majors "
          f"{(v1['pgmajfault'] - v0['pgmajfault']) / durada:.1f}/s")


if __name__ == "__main__":
    main()
