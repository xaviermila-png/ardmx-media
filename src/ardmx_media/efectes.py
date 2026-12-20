"""Capa d'efectes: sons curts que es disparen (Base+9 a Base+11).

Regles (ESPECIFICACIO_v1.md, secció 5, «Comportament dels efectes»):

- Sonen per sobre del so del vídeo i de la música, sense aturar-los (la
  mescla és la del DAC, `ardmx_dac`).
- Un efecte es dispara quan el canal passa a un valor diferent de 0, o canvia
  a un altre valor diferent de 0. Si es queda amb el mateix valor, no es
  repeteix: per tornar-lo a disparar ha de passar abans per 0.
- Un cop (0–63, i 128–255): sona una vegada; si el canal torna a 0, acaba igualment.
- Bucle (64–127): es repeteix mentre el canal mantingui el valor, i s'atura
  quan passa a 0 o canvia a un altre efecte.
- Un efecte nou substitueix el que sonava.
- Un .mp4 és imatge i so: la imatge només es veu amb el Visual a 0 (ho decideix
  `main`, amb `imatge_mp4`); el so sona sempre, des d'aquest reproductor.
- Sense DMX (carta): s'atura. Decisió de l'usuari (20/12/2026): en tornar el
  DMX, un efecte en bucle torna a sonar si el canal el manté; un efecte un cop
  no es repeteix fins que el canal passi per 0.
- Efecte inexistent: es comporta com el 0 (s'anota al registre a `main`).
"""

import os

# Cada quant es pregunta a l'mpv si l'efecte ja ha acabat.
INTERVAL_CONSULTA = 0.1
# Després d'un dispar, l'mpv triga una mica a començar el fitxer: fins llavors
# encara diu que està inactiu, i no s'ha de prendre com un efecte acabat.
MARGE_INICI = 0.5
PAS_VOLUM = 0.001


class CapaEfectes:
    def __init__(self, reproductor):
        self.reproductor = reproductor
        # Últim valor del canal que s'ha tingut en compte (per detectar els dispars).
        self.ultim_valor = 0
        self.ruta = None          # efecte que sona (None = cap)
        self.bucle = False
        self.dispar = 0           # comptador: canvia a cada dispar (la imatge torna a començar)
        self.sense_dmx = True
        self.volum_enviat = None
        self._ult_consulta = 0.0
        self._t_dispar = 0.0

    @property
    def sonant(self):
        return self.ruta is not None

    def actualitza(self, ara, sense_dmx, valor, ruta, mode, volum):
        """Aplica el canal d'efecte. Retorna True si ha començat o s'ha aturat un efecte.

        `valor` és el valor filtrat de Base+9 (None si encara no n'hi ha),
        `ruta` el fitxer d'aquest número (None si no existeix), `mode` el de
        Base+11 ("un_cop" o "bucle") i `volum` el de Base+10.
        """
        valor = valor or 0
        bucle = mode == "bucle"
        nivell = round((255 if volum is None else volum) / 255, 4)
        if self.volum_enviat is None or abs(nivell - self.volum_enviat) >= PAS_VOLUM \
                or (nivell != self.volum_enviat and nivell in (0.0, 1.0)):
            self.reproductor.posar_volum(nivell)
            self.volum_enviat = nivell

        if sense_dmx:
            if not self.sense_dmx:
                self.sense_dmx = True
                if self.sonant:
                    self._atura()
                    return True
            return False

        if self.sense_dmx:
            # Torna el DMX (o arriba per primer cop).
            self.sense_dmx = False
            if valor != self.ultim_valor:
                return self._canvi_valor(ara, valor, ruta, bucle)
            if valor and ruta and bucle:
                self._dispara(ara, ruta, bucle)
                return True
            return False

        if valor != self.ultim_valor:
            return self._canvi_valor(ara, valor, ruta, bucle)

        canvi = False
        if self.sonant and bucle != self.bucle:
            # Canvi de mode mentre sona: d'un cop a bucle es continua repetint;
            # de bucle a un cop, acaba la volta que fa.
            self.reproductor.posar_bucle(bucle)
            self.bucle = bucle
        if self.sonant and ara - self._ult_consulta >= INTERVAL_CONSULTA \
                and ara - self._t_dispar >= MARGE_INICI:
            self._ult_consulta = ara
            if self.reproductor.inactiu():
                self.ruta = None
                canvi = True
        return canvi

    def _canvi_valor(self, ara, valor, ruta, bucle):
        self.ultim_valor = valor
        if valor and ruta:
            self._dispara(ara, ruta, bucle)
            return True
        # Canal a 0 (o efecte inexistent): el bucle s'atura; un cop acaba sol.
        if self.sonant and self.bucle:
            self._atura()
            return True
        return False

    def _dispara(self, ara, ruta, bucle):
        self.reproductor.carregar(ruta, bucle=bucle, pausa=False)
        self.ruta = ruta
        self.bucle = bucle
        self.dispar += 1
        self._t_dispar = ara

    def _atura(self):
        self.reproductor.silenci()
        self.ruta = None

    def imatge_mp4(self):
        """("efecte", (ruta, dispar)) si sona un efecte .mp4; si no, None."""
        if self.ruta and os.path.splitext(self.ruta)[1].lower() == ".mp4":
            return ("efecte", (self.ruta, self.dispar))
        return None

    def text(self):
        if not self.sonant:
            return "cap"
        return f"{os.path.basename(self.ruta)} ({'bucle' if self.bucle else 'un cop'})"
