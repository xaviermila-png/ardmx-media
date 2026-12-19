"""Capa d'imatge: aplica el visual i el mode (Base+0 i Base+1) a la pantalla.

Regles (ESPECIFICACIO_v1.md, secció 5, «Comportament de la capa d'imatge»):

- Bucle (mode 0–63, el valor per defecte): el vídeo es repeteix sense parar.
- Un cop: en acabar es queda a l'última imatge.
- Pausa: congela la imatge; en tornar a un cop o bucle continua des d'on era.
- Stop: pantalla negra, però el visual queda seleccionat. En passar a un cop
  o bucle comença des del principi. De stop a pausa continua negre.
- D'un cop a bucle: si encara es reprodueix, continua sense tall; si ja havia
  acabat, torna a començar des del principi.
- Visual nou: sempre des del principi, amb el mode del moment (en pausa, es
  queda aturat a la primera imatge; en stop, negre).
- Fotos: es veuen en qualsevol mode excepte stop.

Aquesta classe no parla amb l'mpv directament: fa servir un objecte pantalla
(`reproductor.Pantalla`, o un de simulat a les proves) amb aquests mètodes:
mostrar_carta(), mostrar_negra(), carregar(ruta, bucle, pausa),
posar_bucle(bool), posar_pausa(bool), ha_acabat() i reiniciar_en_bucle().
"""

MODE_PER_DEFECTE = "bucle"


class CapaImatge:
    def __init__(self, pantalla):
        self.pantalla = pantalla
        # Què es veu: ("carta", None), ("negre", None) o ("fitxer", ruta).
        # L'mpv arrenca mostrant la carta.
        self.mostrant = ("carta", None)
        self.mode = None
        # Visual seleccionat mentre el mode és stop: si després passa a pausa,
        # continua negre (no hi ha cap imatge per congelar).
        self.ruta_en_stop = None

    def actualitza(self, objectiu, mode):
        """Aplica l'objectiu de pantalla i el mode. Retorna True si ha canviat res.

        `objectiu` és ("carta", None), ("negre", None) o ("fitxer", ruta), com
        el retorna `main.pantalla_desitjada`. Si falla una ordre a l'mpv, l'estat
        no s'actualitza i es torna a intentar a la volta següent.
        """
        mode = mode or MODE_PER_DEFECTE
        tipus, ruta = objectiu

        if tipus == "carta":
            if self.mostrant[0] == "carta":
                return False
            self.pantalla.mostrar_carta()
            self._estat(("carta", None), mode, ruta_en_stop=None)
            return True

        if tipus == "negre":
            return self._negre(mode, ruta_en_stop=None)

        # Hi ha un fitxer seleccionat.
        if mode == "stop":
            return self._negre(mode, ruta_en_stop=ruta)

        if mode == "pausa" and self.ruta_en_stop == ruta and self.mostrant[0] == "negre":
            # De stop a pausa amb el mateix visual: continua negre.
            return self._negre(mode, ruta_en_stop=ruta)

        if self.mostrant != ("fitxer", ruta):
            # Visual nou (o tornada de stop, del negre o de la carta): des del principi.
            self.pantalla.carregar(ruta, bucle=(mode == "bucle"), pausa=(mode == "pausa"))
            self._estat(("fitxer", ruta), mode, ruta_en_stop=None)
            return True

        if mode == self.mode:
            return False

        # El mateix fitxer, canvi de mode.
        if mode == "pausa":
            self.pantalla.posar_pausa(True)
        elif mode == "un_cop":
            self.pantalla.posar_bucle(False)
            self.pantalla.posar_pausa(False)
        elif mode == "bucle":
            if self.pantalla.ha_acabat():
                # Ja era aturat a l'última imatge (un cop acabat): des del principi.
                self.pantalla.reiniciar_en_bucle()
            else:
                self.pantalla.posar_bucle(True)
                self.pantalla.posar_pausa(False)
        self.mode = mode
        return True

    def _negre(self, mode, ruta_en_stop):
        canvi = self.mostrant[0] != "negre"
        if canvi:
            self.pantalla.mostrar_negra()
        self._estat(("negre", None), mode, ruta_en_stop)
        return canvi

    def _estat(self, mostrant, mode, ruta_en_stop):
        self.mostrant = mostrant
        self.mode = mode
        self.ruta_en_stop = ruta_en_stop
