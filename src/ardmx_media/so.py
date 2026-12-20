"""Capa de so: música o so de fons (Base+5 a Base+8).

Regles (ESPECIFICACIO_v1.md, secció 5, «Comportament de la capa de so»):

- Funciona igual que la capa d'imatge, però només amb so, amb els mateixos
  quatre modes (bucle, un cop, pausa, stop). Per això cada reproductor fa
  servir una `imatge.CapaImatge`: el «negre» hi és silenci.
- És independent de la capa d'imatge.
- Àudio inexistent: silenci (s'anota al registre a `main`).
- Fos d'àudio (Base+8), **encadenat** (decisió de l'usuari, 20/12/2026: els
  ambients, per exemple grills → ocells, no han de tenir un silenci al mig):
  l'actual baixa i el nou puja alhora, tots dos amb la durada sencera. Per
  això hi ha dos reproductors (A i B), que s'alternen.
- Sense DMX (carta): silenci de cop. En tornar el DMX, la música torna a
  començar des del principi, sense fos.

Si l'àudio torna a canviar durant un fos, el reproductor que s'apagava es
reaprofita: si ja tenia l'àudio nou, puja des del nivell on era; si no, es
talla i hi comença l'àudio nou des de silenci.
"""

import os

from .imatge import CapaImatge

SILENCI = ("negre", None)
# Canvi mínim de volum (sobre 1) per enviar una ordre nova a l'mpv.
PAS_VOLUM = 0.001


class Veu:
    """Un reproductor d'àudio amb la seva capa de modes i el nivell del fos."""

    def __init__(self, reproductor):
        self.reproductor = reproductor
        self.capa = CapaImatge(reproductor)
        self.objectiu = SILENCI
        self.nivell = 0.0
        self.volum_enviat = None
        self.direccio = 0      # +1 pujant, -1 baixant, 0 quiet
        self._t0 = 0.0
        self._n0 = 0.0

    def comenca(self, ara, direccio):
        self._t0, self._n0, self.direccio = ara, self.nivell, direccio

    def avanca(self, ara, durada):
        if self.direccio == 0:
            return
        pas = (ara - self._t0) / durada if durada > 0 else 1.0
        self.nivell = min(1.0, max(0.0, self._n0 + self.direccio * pas))
        if (self.direccio > 0 and self.nivell >= 1.0) or (self.direccio < 0 and self.nivell <= 0.0):
            self.direccio = 0


class CapaSo:
    def __init__(self, reproductor_a, reproductor_b):
        self.veus = [Veu(reproductor_a), Veu(reproductor_b)]
        self.activa = 0
        # L'objectiu que es demana (el de la veu activa).
        self.objectiu = ("carta", None)
        for veu in self.veus:
            veu.objectiu = ("carta", None)
            veu.capa.mostrant = ("carta", None)

    @property
    def veu_activa(self):
        return self.veus[self.activa]

    def actualitza(self, ara, objectiu, mode, durada, volum_so):
        """Aplica l'àudio, el mode, el fos i el volum (Base+7).

        `objectiu` és ("carta", None) sense DMX, ("negre", None) per a silenci
        o ("fitxer", ruta). Retorna True si ha canviat el fitxer o el mode
        d'alguna veu. El volum de cada veu s'envia abans de carregar-hi un
        fitxer, perquè un àudio que entra amb fos no soni de cop.
        """
        volum = (255 if volum_so is None else volum_so) / 255
        if objectiu != self.objectiu:
            # Els nivells han d'estar al dia abans de decidir el fos nou.
            for veu in self.veus:
                veu.avanca(ara, durada)
            self._canvia(ara, objectiu, durada)
            self.objectiu = objectiu

        canvi = False
        for veu in self.veus:
            veu.avanca(ara, durada)
            if veu is not self.veu_activa and veu.nivell <= 0.0 and veu.direccio == 0:
                # Ja s'ha apagat del tot: s'atura perquè no gasti CPU.
                if veu.objectiu[0] == "fitxer":
                    veu.objectiu = SILENCI
            nivell = round(volum * veu.nivell, 4)
            if veu.volum_enviat is None or abs(nivell - veu.volum_enviat) >= PAS_VOLUM \
                    or (nivell != veu.volum_enviat and nivell in (0.0, 1.0)):
                veu.reproductor.posar_volum(nivell)
                veu.volum_enviat = nivell
            canvi |= veu.capa.actualitza(veu.objectiu, mode)
        return canvi

    def _canvia(self, ara, objectiu, durada):
        directe = (durada <= 0 or objectiu[0] == "carta" or self.objectiu[0] == "carta")
        if directe:
            for veu in self.veus:
                veu.objectiu = SILENCI if objectiu[0] != "carta" else objectiu
                veu.nivell, veu.direccio = 0.0, 0
            activa = self.veu_activa
            activa.objectiu = objectiu
            activa.nivell = 1.0 if objectiu[0] == "fitxer" else 0.0
            return

        vella = self.veu_activa
        nova = self.veus[1 - self.activa]
        if nova.objectiu != objectiu or nova.nivell <= 0.0:
            # Comença l'àudio nou des de silenci (talla el que s'hi apagava).
            nova.objectiu = objectiu
            nova.nivell = 0.0
            if nova.capa.mostrant == objectiu:
                # Era el mateix fitxer, però ja apagat: ha de tornar a començar.
                nova.capa.mostrant = SILENCI
        vella.comenca(ara, -1)
        nova.comenca(ara, +1)
        self.activa = 1 - self.activa

    def text(self):
        """Resum per al monitor i el registre."""
        parts = []
        for veu in self.veus:
            mostrant = veu.capa.mostrant
            if mostrant[0] == "fitxer":
                parts.append(f"{os.path.basename(mostrant[1])} ({veu.capa.mode}, {round(veu.nivell * 100)} %)")
        return " + ".join(parts) if parts else "silenci"
