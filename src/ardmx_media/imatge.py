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

Efectes .mp4 (pas 7): amb el Visual a 0 (negre), la imatge d'un efecte .mp4
es mostra a la pantalla, sense el so (el so el fa el reproductor d'efectes).
Amb qualsevol visual a la pantalla, l'efecte no la interromp mai.

Aquesta classe no parla amb l'mpv directament: fa servir un objecte pantalla
(`reproductor.Pantalla`, o un de simulat a les proves) amb aquests mètodes:
mostrar_carta(), mostrar_negra(), carregar(ruta, bucle, pausa),
posar_bucle(bool), posar_pausa(bool), ha_acabat() i reiniciar_en_bucle();
i, per a la imatge dels efectes, carregar_efecte(ruta, bucle, inici).

La capa de so (`so.py`) fa servir aquesta mateixa classe amb un reproductor
d'àudio: el «negre» hi és silenci.
"""

MODE_PER_DEFECTE = "bucle"


class CapaImatge:
    def __init__(self, pantalla):
        self.pantalla = pantalla
        # Què es veu: ("carta", None), ("negre", None) o ("fitxer", ruta).
        # L'mpv arrenca mostrant la imatge negra (la carta només surt sense DMX).
        self.mostrant = ("negre", None)
        self.mode = None
        # Visual seleccionat mentre el mode és stop: si després passa a pausa,
        # continua negre (no hi ha cap imatge per congelar).
        self.ruta_en_stop = None
        self.bucle_efecte = None

    def actualitza(self, objectiu, mode, bucle_efecte=False, inici_efecte=None):
        """Aplica l'objectiu de pantalla i el mode. Retorna True si ha canviat res.

        `objectiu` és ("carta", None), ("negre", None), ("fitxer", ruta) o
        ("efecte", (ruta, dispar)). Si falla una ordre a l'mpv, l'estat no
        s'actualitza i es torna a intentar a la volta següent.

        Per a un efecte: `bucle_efecte` és el mode de l'efecte i `inici_efecte`
        una funció que retorna on és el so de l'efecte (en segons), perquè la
        imatge comenci al mateix punt.
        """
        mode = mode or MODE_PER_DEFECTE
        tipus, ruta = objectiu

        if tipus == "efecte":
            return self._efecte(objectiu, bucle_efecte, inici_efecte)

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

    def _efecte(self, objectiu, bucle, inici_efecte):
        if self.mostrant != objectiu:
            inici = inici_efecte() if inici_efecte else 0.0
            self.pantalla.carregar_efecte(objectiu[1][0], bucle, inici)
            self.mostrant = objectiu
            self.bucle_efecte = bucle
            self.ruta_en_stop = None
            return True
        if bucle != self.bucle_efecte:
            self.pantalla.posar_bucle(bucle)
            self.bucle_efecte = bucle
            return True
        return False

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


# Temps que el fos es queda en negre abans de carregar el fitxer nou: així el
# negre arriba de debò a la pantalla abans que l'mpv canviï de fitxer.
ESPERA_NEGRE = 0.1
# Màxim que s'espera la primera imatge del fitxer nou abans de pujar igualment.
ESPERA_MAXIMA = 3.0


class FosImatge:
    """Fos a negre i d'entrada en canviar de visual (Base+3).

    Amb una durada D > 0, un canvi de visual fa:

    1. fos a negre del visual actual en D/2;
    2. negre ferm durant ESPERA_NEGRE;
    3. canvi de fitxer, i espera en negre fins que la pantalla en mostra la
       primera imatge (`llesta`), com a molt ESPERA_MAXIMA;
    4. fos d'entrada del nou en D/2, comptat des que la imatge ja és a la pantalla.

    No hi ha fos encadenat entre dos vídeos (la Zero 2W no en té prou potència).

    - Del negre a un fitxer només hi ha l'espera i el fos d'entrada; d'un fitxer
      al negre, només fos a negre.
    - La carta (sense DMX) i una durada 0 fan el canvi directe.
    - Si el visual torna a canviar durant el fos, continua des del nivell on
      era: no hi ha salts.

    `actualitza` retorna (objectiu que s'ha de mostrar, factor 0..1), on el
    factor multiplica la brillantor i el volum del vídeo. `llesta` diu si el
    fitxer que es mostra ara ja té la primera imatge a la pantalla.
    """

    def __init__(self):
        self.aplicat = ("carta", None)
        self.estat = "quiet"   # quiet, baixant, negre, esperant o pujant
        self.factor = 1.0
        self._t0 = 0.0
        self._f0 = 1.0
        self.espera_esgotada = False

    def actualitza(self, ara, objectiu, durada, llesta=True):
        meitat = durada / 2
        if objectiu[0] == "carta" or self.aplicat[0] == "carta" or meitat <= 0:
            # Sense DMX, en tornar-hi o sense fos: canvi directe.
            self.aplicat = objectiu
            self.estat = "quiet"
            self.factor = 1.0
            return self.aplicat, self.factor

        if self.estat == "quiet":
            if objectiu != self.aplicat:
                if self.aplicat[0] == "negre":
                    self._espera(ara, objectiu)
                else:
                    self._comenca("baixant", ara, self.factor)
        elif self.estat == "baixant":
            if objectiu == self.aplicat:
                # Torna al visual que s'estava apagant: puja des d'on era.
                self._comenca("pujant", ara, self._nivell(ara, meitat))
        elif self.estat == "negre":
            if objectiu == self.aplicat:
                # Torna al visual que s'acabava d'apagar (encara carregat).
                self._comenca("pujant", ara, 0.0)
            elif ara - self._t0 >= ESPERA_NEGRE - 1e-6:
                self._espera(ara, objectiu)
        elif self.estat == "esperant":
            if objectiu != self.aplicat:
                # Un altre visual mentre s'esperava: es carrega el nou.
                self._espera(ara, objectiu)
            elif llesta:
                self._comenca("pujant", ara, 0.0)
            elif ara - self._t0 >= ESPERA_MAXIMA - 1e-6:
                self.espera_esgotada = True
                self._comenca("pujant", ara, 0.0)
        elif self.estat == "pujant":
            if objectiu != self.aplicat:
                self._comenca("baixant", ara, self._nivell(ara, meitat))

        self.factor = self._nivell(ara, meitat)

        if self.estat == "baixant" and self.factor <= 0:
            self.factor = 0.0
            if objectiu[0] == "negre":
                # Del fitxer al negre: no cal fos d'entrada.
                self.aplicat = objectiu
                self.estat = "quiet"
            else:
                self._comenca("negre", ara, 0.0)
        elif self.estat == "pujant" and self.factor >= 1:
            self.factor = 1.0
            self.estat = "quiet"
        return self.aplicat, self.factor

    def _espera(self, ara, objectiu):
        """Canvia de fitxer amb la pantalla a negre i n'espera la primera imatge."""
        self.aplicat = objectiu
        self.factor = 0.0
        if objectiu[0] == "negre":
            self.estat = "quiet"
        else:
            self._comenca("esperant", ara, 0.0)

    def _comenca(self, estat, ara, nivell):
        self.estat = estat
        self._t0 = ara
        self._f0 = nivell

    def _nivell(self, ara, meitat):
        if self.estat == "quiet":
            return self.factor
        if self.estat in ("negre", "esperant"):
            return 0.0
        pas = (ara - self._t0) / meitat if meitat > 0 else 1.0
        if self.estat == "baixant":
            return max(0.0, self._f0 - pas)
        return min(1.0, self._f0 + pas)
