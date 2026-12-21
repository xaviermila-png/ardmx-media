"""Canals DMX del mòdul i filtre de canvis de 3 trames."""

TRAMES_FILTRE = 3


def canals(trama, base, n=12):
    """Retorna els `n` canals ocupats pel mòdul a partir de l'adreça base."""
    return [trama[index] if index < len(trama) else 0 for index in range(base, base + n)]


class FiltreCanvis:
    """Només accepta un valor nou quan s'ha repetit en `trames` trames seguides.

    Així una trama errònia o un valor de pas (per exemple, mentre l'ARDMX
    passa de 3 a 7) no canvia res. Fins que no hi ha cap valor estable,
    `valor` és None.
    """

    def __init__(self, trames=TRAMES_FILTRE):
        self.trames = trames
        self.reinicia()

    def reinicia(self):
        self.valor = None
        self._candidat = None
        self._repeticions = 0

    def alimenta(self, valor):
        """Afegeix el valor d'una trama i retorna el valor estable."""
        if valor == self.valor:
            self._candidat = None
            self._repeticions = 0
        elif valor == self._candidat:
            self._repeticions += 1
        else:
            self._candidat = valor
            self._repeticions = 1

        if self._candidat is not None and self._repeticions >= self.trames:
            self.valor = self._candidat
            self._candidat = None
            self._repeticions = 0
        return self.valor


# Noms dels 12 canals a partir de l'adreça base (ESPECIFICACIO_v1.md, secció 5).
NOMS_CANALS = (
    "visual",           # Base+0
    "mode_imatge",      # Base+1
    "brillantor",       # Base+2
    "fos_imatge",       # Base+3
    "volum_video",      # Base+4
    "audio",            # Base+5
    "mode_so",          # Base+6
    "volum_so",         # Base+7
    "fos_audio",        # Base+8
    "efecte",           # Base+9
    "volum_efectes",    # Base+10
    "mode_efecte",      # Base+11
)

FOS_MAXIM = 10.0  # segons amb el canal de fos a 255


def mode_reproduccio(valor):
    """Mode de la capa d'imatge o de so (ordre del 19/12/2026).

    0–63 bucle · 64–127 un cop · 128–191 pausa · 192–255 stop. Amb el canal
    a 0 (sense programar) el vídeo es veu en bucle.
    """
    if valor < 64:
        return "bucle"
    if valor < 128:
        return "un_cop"
    if valor < 192:
        return "pausa"
    return "stop"


def mode_efecte(valor):
    """Mode de l'efecte, en dues meitats: 0–127 un cop · 128–255 bucle.

    Canvi de l'usuari (21/12/2026): pujar el control al màxim ha de fer bucle.
    """
    return "bucle" if valor >= 128 else "un_cop"


def durada_fos(valor):
    """Durada del fos en segons: 0 = canvi directe, 255 = 10 s, lineal."""
    return round(valor * FOS_MAXIM / 255, 2)


class EstatCanals:
    """Descodifica els 12 canals del mòdul trama a trama.

    Visual, àudio, efecte i els tres modes passen pel filtre de 3 trames
    (els modes es filtren ja descodificats: moure un fader dins del mateix
    tram no és un canvi). Brillantor, fosos i volums s'apliquen de seguida.
    Els valors filtrats són None fins que n'hi ha un d'estable.
    """

    FILTRATS = {
        "visual": None,
        "mode_imatge": mode_reproduccio,
        "audio": None,
        "mode_so": mode_reproduccio,
        "efecte": None,
        "mode_efecte": mode_efecte,
    }

    def __init__(self, trames=TRAMES_FILTRE):
        self.filtres = {nom: FiltreCanvis(trames) for nom in self.FILTRATS}
        self.reinicia()

    def reinicia(self):
        """Oblida l'estat (per exemple, en canviar l'adreça base)."""
        for filtre in self.filtres.values():
            filtre.reinicia()
        self.crus = None
        self.immediats = {}

    def alimenta(self, valors):
        """Afegeix els 12 valors d'una trama."""
        self.crus = list(valors)
        for index, nom in enumerate(NOMS_CANALS):
            valor = valors[index]
            if nom in self.filtres:
                descodifica = self.FILTRATS[nom]
                self.filtres[nom].alimenta(descodifica(valor) if descodifica else valor)
            else:
                self.immediats[nom] = valor

    def valor(self, nom):
        if nom in self.filtres:
            return self.filtres[nom].valor
        return self.immediats.get(nom)

    @property
    def visual(self):
        return self.filtres["visual"].valor

    def resum(self):
        """Diccionari amb tots els valors descodificats (per al registre i el monitor)."""
        return {nom: self.valor(nom) for nom in NOMS_CANALS}
