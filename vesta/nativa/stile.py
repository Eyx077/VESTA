#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtGui import QColor, QFont, QFontDatabase
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QWidget

from ..percorsi import risorsa

CARTELLA_RISORSE = risorsa("vesta/nativa/risorse")
CARTELLA_FONT = CARTELLA_RISORSE / "font"


def _url(percorso: Path) -> str:
    return percorso.as_posix()


N_950, N_900, N_850, N_800 = "#060C13", "#0E141D", "#141B24", "#1A222C"
N_700, N_600, N_500, N_400 = "#2B343E", "#434B55", "#656D76", "#899098"
N_300, N_200, N_100, N_50 = "#AFB5BC", "#D1D5D9", "#E9EBEE", "#F7F8FA"
N_0 = "#FFFFFF"
N_INCASSATO_SCURO = "#03060B"

PINO_800, PINO_700, PINO_600 = "#003315", "#004B22", "#006732"
PINO_500, PINO_400, PINO_300 = "#158445", "#53A36C", "#94C6A0"

EMBER_700, EMBER_600, EMBER_500 = "#982F00", "#CE4700", "#EF5D0D"
EMBER_400, EMBER_300 = "#FB9344", "#FFC98E"
EMBER_FORTE_CHIARO = "#7F2400"

AMBRA_500, AMBRA_400 = "#EBB427", "#F4D576"
ATTENZIONE_CHIARO = "#7A5400"

VERDE_700, VERDE_600, VERDE_500 = "#1D6531", "#267C3E", "#3FA058"
ROSSO_600, ROSSO_500, ROSSO_400 = "#AE131C", "#D43031", "#E8595A"

TESTO_SU_ACCENTO = "#FDFCF7"


S1, S2, S3, S4, S5, S6, S7, S8 = 4, 8, 12, 16, 20, 24, 32, 40

RAGGIO_XS, RAGGIO_SM, RAGGIO_MD, RAGGIO_LG = 6, 10, 14, 20

T_2XS, T_XS, T_SM, T_BASE = 11, 12.5, 14, 15.5
T_LG, T_XL, T_2XL, T_3XL, T_4XL = 18, 22, 28, 38, 52

COLONNA = 1280


@dataclass(frozen=True)
class Palette:
    nome: str
    bg: str
    bg_incassato: str
    superficie: str
    superficie_alta: str
    bordo_hairline: str
    bordo: str
    bordo_forte: str
    testo: str
    testo_secondario: str
    testo_terziario: str
    ember: str
    ember_forte: str
    ember_testo: str
    pino: str
    pino_forte: str
    pino_testo: str
    successo: str
    attenzione: str
    pericolo: str
    neutro: str
    ember_velo: str
    pino_velo: str
    successo_velo: str
    attenzione_velo: str
    pericolo_velo: str
    neutro_velo: str
    ombra_alfa: float


def _velo(colore: str, alfa: float) -> str:
    c = QColor(colore)
    return f"rgba({c.red()},{c.green()},{c.blue()},{alfa})"


CHIARA = Palette(
    nome="chiaro",
    bg=N_100, bg_incassato=N_200, superficie=N_0, superficie_alta=N_0,
    bordo_hairline="#D5D8DB", bordo="#C3C7CC", bordo_forte="#9DA2A8",
    testo=N_950, testo_secondario=N_700, testo_terziario=N_600,
    ember=EMBER_700, ember_forte=EMBER_FORTE_CHIARO, ember_testo=TESTO_SU_ACCENTO,
    pino=PINO_700, pino_forte=PINO_800, pino_testo=N_0,
    successo=VERDE_700, attenzione=ATTENZIONE_CHIARO, pericolo=ROSSO_600, neutro=N_600,
    ember_velo=_velo(EMBER_600, 0.12),
    pino_velo=_velo(PINO_600, 0.10),
    successo_velo=_velo(VERDE_600, 0.12),
    attenzione_velo=_velo(AMBRA_500, 0.22),
    pericolo_velo=_velo(ROSSO_600, 0.12),
    neutro_velo=_velo(N_950, 0.06),
    ombra_alfa=0.14,
)

SCURA = Palette(
    nome="scuro",
    bg=N_950, bg_incassato=N_INCASSATO_SCURO, superficie=N_850, superficie_alta=N_800,
    bordo_hairline="#272F38", bordo="#343C45", bordo_forte="#484F58",
    testo=N_50, testo_secondario=N_300, testo_terziario=N_400,
    ember=EMBER_500, ember_forte=EMBER_600, ember_testo=N_950,
    pino=PINO_500, pino_forte=PINO_600, pino_testo=N_950,
    successo=VERDE_500, attenzione=AMBRA_500, pericolo=ROSSO_400, neutro=N_400,
    ember_velo=_velo(EMBER_500, 0.16),
    pino_velo=_velo(PINO_500, 0.16),
    successo_velo=_velo(VERDE_500, 0.16),
    attenzione_velo=_velo(AMBRA_500, 0.16),
    pericolo_velo=_velo(ROSSO_500, 0.18),
    neutro_velo=_velo(N_50, 0.10),
    ombra_alfa=0.40,
)

FASCIA_STILI: Dict[str, Dict[str, object]] = {
    "fermo":   {"velo": "neutro_velo",      "colore": "testo_terziario", "pulsa": False},
    "calmo":   {"velo": "successo_velo",    "colore": "successo",        "pulsa": False},
    "osserva": {"velo": "attenzione_velo",  "colore": "attenzione",      "pulsa": True},
    "allerta": {"velo": "ember_velo",       "colore": "ember",           "pulsa": True},
    "guasto":  {"velo": "pericolo_velo",    "colore": "pericolo",        "pulsa": False},
}

NOME_IMPOSTAZIONE_TEMA = "tema"
NOME_IMPOSTAZIONE_GEOMETRIA = "geometria_finestra"
NOME_IMPOSTAZIONE_MOVIMENTO = "movimento_ridotto"


def palette_preferita() -> Palette:
    from PySide6.QtCore import QSettings
    valore = QSettings("VAB-CM", "VESTA").value(NOME_IMPOSTAZIONE_TEMA)
    return SCURA if valore == "scuro" else CHIARA


_movimento_ridotto: Optional[bool] = None


def movimento_ridotto() -> bool:
    # letta a ogni battito della fascia: senza cache sarebbe un accesso al registro ogni 3 secondi
    global _movimento_ridotto
    if _movimento_ridotto is None:
        from PySide6.QtCore import QSettings
        # QSettings restituisce "false" come stringa, non come bool
        valore = QSettings("VAB-CM", "VESTA").value(NOME_IMPOSTAZIONE_MOVIMENTO, "false")
        _movimento_ridotto = str(valore).lower() in ("true", "1")
    return _movimento_ridotto


def imposta_movimento_ridotto(valore: bool) -> None:
    from PySide6.QtCore import QSettings
    global _movimento_ridotto
    _movimento_ridotto = bool(valore)
    QSettings("VAB-CM", "VESTA").setValue(NOME_IMPOSTAZIONE_MOVIMENTO, "true" if valore else "false")


_RIPIEGO_SERIF = "Georgia, 'Times New Roman', serif"
_RIPIEGO_SANS = "'Segoe UI', 'Helvetica Neue', sans-serif"
_RIPIEGO_MONO = "'Cascadia Mono', Consolas, 'Courier New', monospace"


@dataclass(frozen=True)
class Tipografia:
    serif: str
    sans: str
    mono: str


def carica_tipografia() -> Tipografia:
    famiglie: Dict[str, List[str]] = {}
    if CARTELLA_FONT.is_dir():
        for f in sorted(CARTELLA_FONT.glob("*.ttf")) + sorted(CARTELLA_FONT.glob("*.otf")):
            idx = QFontDatabase.addApplicationFont(str(f))
            if idx < 0:
                continue
            for nome in QFontDatabase.applicationFontFamilies(idx):
                chiave = ("serif" if "Serif" in nome else
                          "mono" if "Mono" in nome else
                          "sans" if "Sans" in nome else None)
                if chiave:
                    famiglie.setdefault(chiave, []).append(nome)

    def _scegli(chiave: str, ripiego: str) -> str:
        nomi = famiglie.get(chiave)
        if not nomi:
            return ripiego
        # il nome piu' corto: Qt registra "IBM Plex Sans Medium" come famiglia a se'
        base = min(sorted(nomi), key=len)
        return f"'{base}', {ripiego}"

    return Tipografia(
        serif=_scegli("serif", _RIPIEGO_SERIF),
        sans=_scegli("sans", _RIPIEGO_SANS),
        mono=_scegli("mono", _RIPIEGO_MONO),
    )


def spazia(widget: QWidget, em: float) -> None:
    font = widget.font()
    font.setLetterSpacing(QFont.PercentageSpacing, 100 + em * 100)
    widget.setFont(font)


_OMBRE = {"sm": (1, 4, 0.7), "md": (6, 22, 1.0), "lg": (10, 38, 1.3)}

MARGINE_OMBRA = {"sm": S1, "md": S3, "lg": S5}


def applica_ombra(widget: QWidget, palette: Palette, livello: str = "md") -> None:
    scostamento, sfocatura, fattore = _OMBRE.get(livello, _OMBRE["md"])
    effetto = QGraphicsDropShadowEffect(widget)
    effetto.setOffset(0, scostamento)
    effetto.setBlurRadius(sfocatura)
    colore = QColor(0, 0, 0)
    colore.setAlphaF(min(0.85, palette.ombra_alfa * fattore))
    effetto.setColor(colore)
    widget.setGraphicsEffect(effetto)


def foglio_qss(p: Palette, tipo: Tipografia) -> str:
    freccia_su = _url(CARTELLA_RISORSE / "freccia_su.png")
    freccia_giu = _url(CARTELLA_RISORSE / "freccia_giu.png")
    return f"""
    /* -- base --------------------------------------------------------------
       NIENTE `background` qui dentro: si applicherebbe anche a ogni QLabel,
       che in Qt e' trasparente per natura, e ogni testo finirebbe dentro un
       rettangolo opaco. Lo sfondo si dichiara per widget, sotto. */
    QWidget {{
        color: {p.testo};
        font-family: {tipo.sans};
        font-size: {T_SM}px;
    }}
    QMainWindow, QWidget#Root, QStackedWidget {{ background: {p.bg}; }}
    QLabel {{ background: transparent; }}
    QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QToolTip {{
        background: {p.testo};
        color: {p.bg};
        border: none;
        padding: {S2}px {S3}px;
        border-radius: {RAGGIO_XS}px;
        font-size: {T_XS}px;
    }}

    /* -- barra laterale ---------------------------------------------------
       Pattern nativo desktop: navigazione verticale, non i tab orizzontali
       del web. Colore pino: e' l'identita' del progetto. */
    QFrame#Sidebar {{
        background: {p.superficie};
        border: none;
        border-right: 1px solid {p.bordo_hairline};
    }}
    QLabel#Marchio {{
        font-family: {tipo.serif};
        font-size: {T_XL}px;
        font-weight: 600;
        color: {p.pino};
    }}
    QLabel#MarchioSotto {{
        color: {p.testo_terziario};
        font-size: {T_2XS}px;
    }}
    QPushButton#NavBottone {{
        text-align: left;
        padding: {S3}px {S4}px;
        border: none;
        border-radius: {RAGGIO_SM}px;
        color: {p.testo_secondario};
        font-size: {T_SM}px;
        font-weight: 500;
        background: transparent;
    }}
    QPushButton#NavBottone:hover {{
        background: {p.bg_incassato};
        color: {p.testo};
    }}
    QPushButton#NavBottone:focus {{
        border: 2px solid {p.pino};
        padding: {S3 - 2}px {S4 - 2}px;
    }}
    QPushButton#NavBottone:checked {{
        background: {p.pino_velo};
        color: {p.pino};
        font-weight: 600;
    }}
    QLabel#Postazione {{
        color: {p.testo_terziario};
        font-size: {T_2XS}px;
    }}

    /* -- fascia di stato ---------------------------------------------------
       L'elemento piu' importante dell'interfaccia: fissa sopra ogni
       schermata, deve leggersi dall'altra parte della stanza. La velatura e
       il colore della parola li mette fascia_stato.py, che sono gli unici
       due valori che cambiano con lo stato. */
    QFrame#Fascia {{
        border: none;
        border-bottom: 1px solid {p.bordo_hairline};
    }}
    QLabel#FasciaParola {{
        font-family: {tipo.serif};
        font-size: {T_3XL}px;
        font-weight: 600;
    }}
    QLabel#FasciaSpiega {{
        font-size: {T_SM}px;
        color: {p.testo_secondario};
        border-left: 1px solid {p.bordo};
        padding-left: {S4}px;
    }}
    QLabel#FasciaOra {{
        font-family: {tipo.mono};
        font-size: {T_2XS}px;
        color: {p.testo_terziario};
    }}

    /* -- card ---------------------------------------------------------- */
    QFrame#Card {{
        background: {p.superficie};
        border: 1px solid {p.bordo_hairline};
        border-radius: {RAGGIO_MD}px;
    }}
    QFrame#CardIncassata {{
        background: {p.bg_incassato};
        border: 1px solid {p.bordo_hairline};
        border-radius: {RAGGIO_SM}px;
    }}
    QLabel#CardTitolo {{
        color: {p.testo_terziario};
        font-size: {T_2XS}px;
        font-weight: 600;
    }}
    QLabel#CardValore {{
        font-family: {tipo.serif};
        font-size: {T_2XL}px;
        font-weight: 600;
        color: {p.testo};
    }}
    QLabel#CardValore[stato="acceso"] {{ color: {p.attenzione}; }}
    QLabel#CardValore[stato="allarme"] {{ color: {p.ember}; }}
    QLabel#CardSotto {{
        color: {p.testo_terziario};
        font-size: {T_XS}px;
    }}
    QLabel#SezioneTitolo {{
        font-family: {tipo.serif};
        font-size: {T_LG}px;
        font-weight: 600;
        color: {p.testo};
    }}
    QLabel#SezioneNota {{
        color: {p.testo_terziario};
        font-size: {T_XS}px;
    }}

    /* -- avvisi ---------------------------------------------------------- */
    QFrame#Avviso {{
        background: {p.attenzione_velo};
        border: 1px solid {p.attenzione};
        border-radius: {RAGGIO_SM}px;
    }}
    QFrame#AvvisoGrave {{
        background: {p.pericolo_velo};
        border: 1px solid {p.pericolo};
        border-radius: {RAGGIO_SM}px;
    }}
    QFrame#Avviso QLabel, QFrame#AvvisoGrave QLabel {{
        color: {p.testo};
        font-size: {T_XS}px;
    }}

    /* -- pulsanti ---------------------------------------------------------
       Ember riservato all'azione primaria e alle allerte: e' il colore del
       VAB, non un colore qualsiasi. */
    QPushButton {{
        background: {p.superficie};
        color: {p.testo};
        border: 1px solid {p.bordo_forte};
        border-radius: {RAGGIO_SM}px;
        padding: {S2}px {S4}px;
        font-size: {T_XS}px;
        font-weight: 500;
    }}
    QPushButton:hover {{ background: {p.bg_incassato}; border-color: {p.testo_terziario}; }}
    QPushButton:pressed {{ background: {p.bordo}; }}
    QPushButton:focus {{
        border: 2px solid {p.pino};
        padding: {S2 - 1}px {S4 - 1}px;
    }}
    QPushButton:disabled {{
        background: transparent;
        color: {p.testo_terziario};
        border-color: {p.bordo_hairline};
    }}
    QPushButton#Primario {{
        background: {p.ember};
        color: {p.ember_testo};
        border: 1px solid {p.ember};
        font-weight: 600;
        padding: {S3}px {S5}px;
    }}
    QPushButton#Primario:hover {{ background: {p.ember_forte}; border-color: {p.ember_forte}; }}
    QPushButton#Primario:focus {{
        border: 2px solid {p.ember_testo};
        padding: {S3 - 1}px {S5 - 1}px;
    }}
    QPushButton#Primario:disabled {{
        background: transparent;
        color: {p.testo_terziario};
        border-color: {p.bordo_hairline};
    }}
    QPushButton#Piccolo {{ padding: {S1}px {S3}px; font-size: {T_2XS}px; }}
    QPushButton#Piccolo:focus {{ padding: {S1 - 1}px {S3 - 1}px; }}

    /* -- campi -------------------------------------------------------- */
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background: {p.superficie};
        border: 1px solid {p.bordo_forte};
        border-radius: {RAGGIO_XS}px;
        padding: {S2}px {S3}px;
        color: {p.testo};
        selection-background-color: {p.ember};
        selection-color: {p.ember_testo};
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border-color: {p.pino};
    }}
    QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
        color: {p.testo_terziario};
        border-color: {p.bordo_hairline};
    }}
    QComboBox::drop-down {{ border: none; width: {S6}px; }}
    /* Le frecce degli spinbox: senza geometria esplicita Fusion le schiaccia
       dentro il padding del campo e restano due schegge sul bordo destro. */
    QSpinBox, QDoubleSpinBox {{ padding-right: {S6}px; }}
    QSpinBox::up-button, QDoubleSpinBox::up-button,
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-origin: border;
        width: {S5}px;
        background: transparent;
        border: none;
        border-left: 1px solid {p.bordo_hairline};
    }}
    QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-position: top right; }}
    QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-position: bottom right; }}
    QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
    QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
        background: {p.pino_velo};
    }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        image: url({freccia_su}); width: {S3}px; height: {S3}px;
    }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
        image: url({freccia_giu}); width: {S3}px; height: {S3}px;
    }}
    QComboBox QAbstractItemView {{
        background: {p.superficie};
        border: 1px solid {p.bordo};
        selection-background-color: {p.pino_velo};
        selection-color: {p.testo};
        /* qui il focus E' la voce evidenziata: l'anello sarebbe doppio.
           Nella tabella e nell'indice invece serve, e infatti li' non c'e'. */
        outline: none;
    }}
    QCheckBox {{ spacing: {S2}px; font-size: {T_XS}px; background: transparent; }}
    QCheckBox::indicator {{
        width: {S4}px; height: {S4}px;
        border: 1px solid {p.bordo_forte};
        border-radius: {S1}px;
        background: {p.superficie};
    }}
    QCheckBox::indicator:checked {{ background: {p.pino}; border-color: {p.pino}; }}
    QLabel#EtichettaCampo {{ color: {p.testo_secondario}; font-size: {T_XS}px; }}

    /* -- tabella ------------------------------------------------------- */
    QTableView {{
        background: {p.superficie};
        alternate-background-color: {p.bg_incassato};
        gridline-color: transparent;
        border: 1px solid {p.bordo_hairline};
        border-radius: {RAGGIO_SM}px;
        font-size: {T_XS}px;
        selection-background-color: {p.pino_velo};
        selection-color: {p.testo};
    }}
    QTableView::item {{ padding: {S1}px {S2}px; border: none; }}
    QHeaderView {{ background: transparent; }}
    QHeaderView::section {{
        background: {p.superficie};
        color: {p.testo_terziario};
        border: none;
        border-bottom: 1px solid {p.bordo};
        padding: {S2}px {S2}px;
        font-size: {T_2XS}px;
        font-weight: 600;
    }}
    QTableCornerButton::section {{ background: {p.superficie}; border: none; }}

    /* -- guida ----------------------------------------------------------- */
    QTextBrowser {{
        background: {p.superficie};
        border: 1px solid {p.bordo_hairline};
        border-radius: {RAGGIO_MD}px;
        padding: {S3}px;
        font-size: {T_SM}px;
    }}
    QListWidget#IndiceGuida {{
        background: transparent;
        border: none;
        font-size: {T_XS}px;
    }}
    QListWidget#IndiceGuida::item {{
        padding: {S2}px {S3}px;
        border-radius: {RAGGIO_XS}px;
        color: {p.testo_secondario};
    }}
    QListWidget#IndiceGuida::item:selected {{
        background: {p.pino_velo};
        color: {p.pino};
    }}

    /* -- varie ------------------------------------------------------------ */
    QSplitter::handle {{ background: transparent; }}
    QScrollBar:vertical {{
        background: transparent; width: {S3}px; margin: {S1}px;
    }}
    QScrollBar::handle:vertical {{
        background: {p.bordo_forte}; border-radius: {S1}px; min-height: {S6}px;
    }}
    QScrollBar::handle:vertical:hover {{ background: {p.testo_terziario}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
    QScrollBar:horizontal {{ height: 0; }}
    /* #Registro senza prefisso di tipo: lo usa un QPlainTextEdit (storico.py),
       non una QLabel -- un selettore "QLabel#Registro" non l'avrebbe presa. */
    #Registro {{
        font-family: {tipo.mono};
        font-size: {T_2XS}px;
        color: {p.testo_secondario};
        background: {p.bg_incassato};
        border: 1px solid {p.bordo_hairline};
        border-radius: {RAGGIO_SM}px;
        padding: {S2}px;
    }}
    QFrame#Divisore {{
        background: {p.bordo_hairline};
        border: none;
        max-height: 1px; min-height: 1px;
    }}
    QLabel#Striscia {{
        color: {p.testo_secondario};
        font-family: {tipo.mono};
        font-size: {T_2XS}px;
    }}
    QLabel#Piede {{ color: {p.testo_terziario}; font-size: {T_2XS}px; }}
    """


def colore_fascia(p: Palette, classe: str) -> Dict[str, object]:
    voce = FASCIA_STILI.get(classe, FASCIA_STILI["fermo"])
    return {
        "sfondo": getattr(p, str(voce["velo"])),
        "parola": getattr(p, str(voce["colore"])),
        "pulsa": bool(voce["pulsa"]),
    }
