"""
Genera l'icona di VESTA a partire dal logo.

L'originale e' un JPEG quadrato su fondo bianco, con un'ombra finta stampata
dentro l'immagine: non e' un'icona, e' la foto di un'icona. Qui viene ritagliato
il riquadro verde, gli angoli tondi diventano trasparenza vera, e ne escono le
taglie che Windows pretende dentro un unico .ico.

    python strumenti/genera_icona.py [sorgente]

Sorgente predefinita: `vesta/nativa/risorse/logo.png`, cioe' il ritaglio pulito
che questo stesso programma salva la prima volta. Tenerlo nel repository serve a
non dipendere piu' da un file negli Scaricati di qualcuno.

Le taglie piccole non sono una riduzione delle grandi:

  256, 128, 64  il marchio intero, com'e' disegnato
  48, 32        lo stesso marchio ma inquadrato piu' stretto: a queste
                dimensioni il bordo verde e' spazio sprecato, e lo scudo
                perde i tratti prima di guadagnare respiro
  16            ridisegnato a mano, pixel per pixel. A 16 px l'occhio dentro
                lo scudo diventa una macchia: quello che resta leggibile e'
                la sagoma dello scudo e il punto arancione al centro.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

RADICE = Path(__file__).resolve().parent.parent
RISORSE = RADICE / "vesta" / "nativa" / "risorse"

# Campionati dal logo, non scelti a occhio.
VERDE = (0x22, 0x44, 0x2B)
GIALLO = (0xDC, 0xF8, 0x08)
FIAMMA = (0xF4, 0x55, 0x2A)

RAGGIO = 0.215      # raggio degli angoli, in frazione del lato: misurato sul logo
TAGLIE = (256, 128, 64, 48, 32, 16)


def _angoli_tondi(img: Image.Image, fattore: int = 4) -> Image.Image:
    """Trasparenza vera fuori dagli angoli, con il bordo antialiasato.

    La maschera si disegna quattro volte piu' grande e si rimpicciolisce: la
    `rounded_rectangle` di Pillow non fa antialiasing, e un angolo a gradini su
    un'icona da 256 px si vede.
    """
    lato = img.size[0]
    maschera = Image.new("L", (lato * fattore, lato * fattore), 0)
    ImageDraw.Draw(maschera).rounded_rectangle(
        [0, 0, lato * fattore - 1, lato * fattore - 1],
        radius=int(RAGGIO * lato * fattore), fill=255)
    fuori = img.convert("RGB")
    fuori.putalpha(maschera.resize((lato, lato), Image.LANCZOS))
    return fuori


def _ritaglia_riquadro(sorgente: Image.Image) -> Image.Image:
    """Toglie il fondo bianco e l'ombra, lascia il solo riquadro verde."""
    import numpy as np
    a = np.asarray(sorgente.convert("RGB")).astype(int)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    # Il verde del riquadro: l'unico colore dove il canale verde domina
    # restando scuro. L'ombra e' grigia (i tre canali pari), il fondo e' bianco.
    verde = (g > r + 8) & (g > b + 8) & (g < 200)
    ys, xs = np.where(verde)
    if not len(xs):
        raise SystemExit("non trovo il riquadro verde: e' il logo giusto?")
    return sorgente.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))


def _stretta(riquadro: Image.Image, occupazione: float = 0.80) -> Image.Image:
    """Reinquadra il marchio perche' riempia `occupazione` del riquadro.

    Nel logo il marchio occupa il 70% scarso del riquadro: a 256 px e' respiro,
    a 32 px sono quattro pixel di verde per lato che mangiano i tratti dello
    scudo. Si taglia dentro, non si ingrandisce il marchio.
    """
    import numpy as np
    lato = riquadro.size[0]
    dentro = Image.new("L", (lato, lato), 0)
    ImageDraw.Draw(dentro).rounded_rectangle(
        [12, 12, lato - 13, lato - 13], radius=int(RAGGIO * lato), fill=255)
    a = np.asarray(riquadro.convert("RGB")).astype(int)
    segno = (np.asarray(dentro) > 200) & (a[:, :, 0] > 120) & (a[:, :, 2] < 170)
    ys, xs = np.where(segno)
    n = int(max(xs.max() - xs.min(), ys.max() - ys.min()) / occupazione)
    c = lato // 2
    return riquadro.crop((c - n // 2, c - n // 2, c + n // 2, c + n // 2))


def _sedici() -> Image.Image:
    """Il 16 px disegnato a mano: sagoma dello scudo e fiamma al centro.

    Rimpicciolire il marchio vero a 16 px da' una macchia verde-gialla in cui
    non si riconosce niente -- provato, guardato, buttato. Qui restano le due
    sole cose che a questa dimensione dicono ancora "VESTA": la sagoma dello
    scudo e il punto caldo dentro.
    """
    img = Image.new("RGBA", (16, 16), VERDE + (255,))
    d = ImageDraw.Draw(img)
    # Scudo: spalle dritte in alto, punta in basso. Tratto di un pixel.
    d.line([(3, 3), (12, 3), (12, 8), (8, 13), (7, 13), (3, 8), (3, 3)],
           fill=GIALLO + (255,))
    # Fiamma: tre pixel in colonna piu' due ai lati -- alla dimensione giusta
    # per leggersi come un punto caldo e non come un rumore.
    for x, y in ((7, 7), (8, 7), (7, 8), (8, 8), (7, 9), (8, 9), (7, 10), (8, 10)):
        img.putpixel((x, y), FIAMMA + (255,))
    # Angoli: a 16 px un raggio vero non ci sta, si toglie un pixel per angolo.
    for x, y in ((0, 0), (15, 0), (0, 15), (15, 15)):
        img.putpixel((x, y), (0, 0, 0, 0))
    return img


def main() -> int:
    sorgente = Path(sys.argv[1]) if len(sys.argv) > 1 else RISORSE / "logo.png"
    if not sorgente.exists():
        print(f"manca {sorgente}: passa il logo originale come argomento")
        return 1

    # `logo.png` E' gia' il ritaglio pulito, angoli tondi compresi: passarlo di
    # nuovo da `_ritaglia_riquadro` significherebbe cercare il verde in
    # un'immagine i cui angoli sono trasparenti, ritagliare dentro gli angoli
    # gia' arrotondati e poi arrotondarli una seconda volta. Si vede.
    dal_logo = sorgente == RISORSE / "logo.png"
    riquadro = (Image.open(sorgente).convert("RGBA") if dal_logo
                else _ritaglia_riquadro(Image.open(sorgente)))
    stretto = _stretta(riquadro)

    RISORSE.mkdir(parents=True, exist_ok=True)
    if not dal_logo:
        # Il ritaglio pulito entra nel repository: da qui in poi il logo
        # originale non serve piu' a nessuno. 512 e non 1024 perche' la taglia
        # piu' grande che ne esce e' 256: il doppio basta per non vedere la
        # riduzione, e sono 170 KB invece di 730 -- che nella storia di git
        # restano per sempre.
        _angoli_tondi(riquadro.resize((512, 512), Image.LANCZOS)).save(
            RISORSE / "logo.png", optimize=True)

    livelli = []
    for t in TAGLIE:
        if t == 16:
            livelli.append(_sedici())
        else:
            base = stretto if t <= 48 else riquadro
            livelli.append(_angoli_tondi(base.resize((t, t), Image.LANCZOS)))

    livelli[0].save(RISORSE / "icona.png")
    livelli[0].save(RISORSE / "icona.ico", format="ICO",
                    sizes=[(t, t) for t in TAGLIE], append_images=livelli[1:])
    print(f"scritti {RISORSE / 'icona.ico'} ({', '.join(str(t) for t in TAGLIE)}) "
          f"e icona.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
