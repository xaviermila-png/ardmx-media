#!/usr/bin/env python3
"""
ARDMX Video — prototip 1: receptor DMX per la UART de la Raspberry Pi.

Llegeix trames DMX512 (250 kbaud, 8N2) per /dev/serial0 i, executat
directament, mostra els canals BASE..BASE+4 cada cop que canvien i les
trames per segon rebudes.

Ús:  python3 dmx_rx.py [adreca_base]     (per defecte 1)

Com es detecta el BREAK: amb PARMRK actiu, Linux marca el break com la
seqüència 0xFF 0x00 0x00 i un byte 0xFF real com 0xFF 0xFF.
"""
import fcntl
import struct
import sys
import termios
import time

import serial

PORT = "/dev/serial0"

# ioctl termios2 (el mateix que fa servir pyserial per a bauds no estàndard).
# Els tornem a fer servir aquí per canviar només c_iflag sense tocar la velocitat.
TCGETS2 = 0x802C542A
TCSETS2 = 0x402C542B
FMT_TERMIOS2 = "IIIIB19sII"


def obrir_port(port=PORT):
    s = serial.Serial(port, 250000, bytesize=8, parity="N", stopbits=2, timeout=0.05)
    fd = s.fileno()
    buf = bytearray(struct.calcsize(FMT_TERMIOS2))
    fcntl.ioctl(fd, TCGETS2, buf)
    iflag, oflag, cflag, lflag, line, cc, isp, osp = struct.unpack(FMT_TERMIOS2, buf)
    iflag &= ~(termios.IGNBRK | termios.BRKINT | termios.IGNPAR | termios.ISTRIP
               | termios.IXON | termios.IXOFF | termios.INLCR | termios.ICRNL
               | termios.IGNCR)
    iflag |= termios.PARMRK | termios.INPCK
    fcntl.ioctl(fd, TCSETS2, struct.pack(FMT_TERMIOS2, iflag, oflag, cflag, lflag,
                                         line, cc, isp, osp))
    s.reset_input_buffer()
    return s


class LectorDMX:
    """Descodifica el flux de bytes de la UART (amb PARMRK) en trames DMX.
    Porta comptadors perquè es pugui veure on es perd el senyal."""

    def __init__(self):
        self.trama = bytearray()
        self.dins = False   # hem vist un BREAK i estem omplint trama
        self.esc = 0        # 0 normal, 1 després de 0xFF, 2 després de 0xFF 0x00
        self.reset_comptadors()

    def reset_comptadors(self):
        self.n_bytes = 0
        self.n_breaks = 0
        self.n_errors = 0       # errors de trama (framing)
        self.n_trames = 0       # trames completes lliurades
        self.n_descartades = 0  # trames tancades però no vàlides
        self.ultim_start = None

    def alimenta(self, dades):
        """Processa bytes nous i retorna la llista de trames completes."""
        sortida = []
        self.n_bytes += len(dades)
        for b in dades:
            if self.esc == 1:
                if b == 0xFF:            # 0xFF real
                    self.esc = 0
                    self._afegeix(0xFF)
                elif b == 0x00:
                    self.esc = 2
                else:
                    self.esc = 0
                continue
            if self.esc == 2:
                self.esc = 0
                if b == 0x00:            # BREAK: tanca la trama anterior
                    self.n_breaks += 1
                    if self.dins and len(self.trama) > 1:
                        self.ultim_start = self.trama[0]
                        if self.trama[0] == 0x00:
                            sortida.append(bytes(self.trama))
                            self.n_trames += 1
                        else:
                            self.n_descartades += 1
                    self.trama = bytearray()
                    self.dins = True
                else:                    # error de trama: esperem el proper BREAK
                    self.n_errors += 1
                    self.dins = False
                continue
            if b == 0xFF:
                self.esc = 1
                continue
            self._afegeix(b)
        return sortida

    def _afegeix(self, b):
        if self.dins:
            self.trama.append(b)
            if len(self.trama) > 513:    # trama massa llarga
                self.n_descartades += 1
                self.dins = False


def trames(s):
    """Generador: retorna cada trama DMX completa (bytes). trama[0] = start code,
    trama[1] = canal 1, ... Una trama es tanca quan arriba el BREAK següent."""
    lector = LectorDMX()
    while True:
        for t in lector.alimenta(s.read(1024)):
            yield t


def canals(trama, base, n=5):
    """Valors dels canals base..base+n-1 (0 si la trama és més curta)."""
    return [trama[c] if c < len(trama) else 0 for c in range(base, base + n)]


def main():
    base = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    s = obrir_port()
    print(f"Escoltant DMX a {PORT}, canals {base}..{base + 4}  (Ctrl+C per sortir)")
    print("Cada 2 s surt una línia d'estat, encara que no arribi res.")
    lector = LectorDMX()
    anterior = None
    longitud = 0
    t0 = time.monotonic()
    while True:
        for t in lector.alimenta(s.read(1024)):
            longitud = len(t) - 1
            vals = canals(t, base)
            if vals != anterior:
                print("  ".join(f"C{base + i}={v:3d}" for i, v in enumerate(vals)), flush=True)
                anterior = vals
        ara = time.monotonic()
        if ara - t0 >= 2:
            dt = ara - t0
            start = "-" if lector.ultim_start is None else f"0x{lector.ultim_start:02X}"
            print(f"--- {lector.n_bytes / dt:5.0f} bytes/s | {lector.n_breaks / dt:4.1f} BREAK/s | "
                  f"{lector.n_trames / dt:4.1f} trames/s | errors {lector.n_errors} | "
                  f"descartades {lector.n_descartades} (start {start}) | {longitud} canals",
                  flush=True)
            lector.reset_comptadors()
            t0 = ara


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
