#!/usr/bin/env python3
"""Lectura i descodificació de trames DMX512 per UART."""

import serial

PORT = "/dev/serial0"
TCGETS2 = 0x802C542A
TCSETS2 = 0x402C542B
FMT_TERMIOS2 = "IIIIB19sII"


def obrir_port(port=PORT):
    """Obre la UART i activa PARMRK/INPCK sense alterar el baud configurat."""
    import fcntl
    import struct
    import termios

    port_serie = serial.Serial(
        port,
        250000,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_TWO,
        timeout=0.05,
    )
    fd = port_serie.fileno()
    buf = bytearray(struct.calcsize(FMT_TERMIOS2))
    fcntl.ioctl(fd, TCGETS2, buf)
    iflag, oflag, cflag, lflag, line, cc, isp, osp = struct.unpack(FMT_TERMIOS2, buf)
    iflag &= ~(
        termios.IGNBRK
        | termios.BRKINT
        | termios.IGNPAR
        | termios.ISTRIP
        | termios.IXON
        | termios.IXOFF
        | termios.INLCR
        | termios.ICRNL
        | termios.IGNCR
    )
    iflag |= termios.PARMRK | termios.INPCK
    fcntl.ioctl(
        fd,
        TCSETS2,
        struct.pack(FMT_TERMIOS2, iflag, oflag, cflag, lflag, line, cc, isp, osp),
    )
    port_serie.reset_input_buffer()
    return port_serie


# Trames seguides de la mateixa llargada per acceptar-la com a habitual.
REPETICIONS_LLARGADA = 3


class LectorDMX:
    """Descodifica bytes marcats per Linux en trames DMX completes.

    Quan la UART perd bytes (overrun), la trama arriba més curta i els canals
    es corren de lloc. Per això, un cop coneguda la llargada habitual (la de
    REPETICIONS_LLARGADA trames seguides), les trames més curtes es descarten.
    Si la consola passa a enviar trames més curtes de debò, en poques trames
    la llargada nova es fa habitual.
    """

    def __init__(self):
        self.llargada = None
        self._candidata = None
        self._repeticions = 0
        self.trama = bytearray()
        self.dins = False
        self.esc = 0
        self.acumulat = {"trames": 0, "breaks": 0, "errors": 0, "descartades": 0, "bytes": 0}
        self.n_bytes = 0
        self.n_breaks = 0
        self.n_errors = 0
        self.n_trames = 0
        self.n_descartades = 0
        self.reset_comptadors()

    def totals(self):
        """Comptadors des de l'inici, que no es posen a zero (per al monitor)."""
        return {
            "trames": self.acumulat["trames"] + self.n_trames,
            "breaks": self.acumulat["breaks"] + self.n_breaks,
            "errors": self.acumulat["errors"] + self.n_errors,
            "descartades": self.acumulat["descartades"] + self.n_descartades,
            "bytes": self.acumulat["bytes"] + self.n_bytes,
        }

    def reset_comptadors(self):
        """Posa a zero els comptadors de l'interval (els totals es conserven)."""
        self.acumulat = self.totals()
        self.n_bytes = 0
        self.n_breaks = 0
        self.n_errors = 0
        self.n_trames = 0
        self.n_descartades = 0
        self.ultim_start = None

    def alimenta(self, dades):
        """Processa bytes i retorna les trames completes lliurades."""
        sortida = []
        self.n_bytes += len(dades)
        for byte in dades:
            if self.esc == 1:
                if byte == 0xFF:
                    self.esc = 0
                    self._afegeix(0xFF)
                elif byte == 0x00:
                    self.esc = 2
                else:
                    self.esc = 0
                continue

            if self.esc == 2:
                self.esc = 0
                if byte == 0x00:
                    self.n_breaks += 1
                    if self.dins and len(self.trama) > 1:
                        self.ultim_start = self.trama[0]
                        if self.trama[0] == 0x00:
                            if self._llargada_bona(len(self.trama)):
                                sortida.append(bytes(self.trama))
                                self.n_trames += 1
                            else:
                                self.n_descartades += 1
                        else:
                            self.n_descartades += 1
                    self.trama = bytearray()
                    self.dins = True
                else:
                    self.n_errors += 1
                    self.dins = False
                continue

            if byte == 0xFF:
                self.esc = 1
                continue

            self._afegeix(byte)
        return sortida

    def _llargada_bona(self, llargada):
        """Aprèn la llargada habitual i diu si una trama d'aquesta llargada es pot fer servir."""
        if llargada == self.llargada:
            self._candidata = None
            self._repeticions = 0
            return True
        if llargada == self._candidata:
            self._repeticions += 1
        else:
            self._candidata = llargada
            self._repeticions = 1
        if self._repeticions >= REPETICIONS_LLARGADA:
            self.llargada = llargada
            self._candidata = None
            self._repeticions = 0
            return True
        return self.llargada is None or llargada > self.llargada

    def _afegeix(self, byte):
        if self.dins:
            self.trama.append(byte)
            if len(self.trama) > 513:
                self.n_descartades += 1
                self.dins = False


def trames(port_serie):
    lector = LectorDMX()
    while True:
        for trama in lector.alimenta(port_serie.read(1024)):
            yield trama
