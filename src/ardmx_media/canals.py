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
