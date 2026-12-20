# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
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
N_SFONDO_INTERNO_SCURO = "#03060B"

PINO_800, PINO_700, PINO_600 = "#003315", "#004B22", "#006732"
PINO_500, PINO_400, PINO_300 = "#158445", "#53A36C", "#94C6A0"

ARANCIO_700, ARANCIO_600, ARANCIO_500 = "#982F00", "#CE4700", "#EF5D0D"
ARANCIO_400, ARANCIO_300 = "#FB9344", "#FFC98E"
ARANCIO_FORTE_CHIARO = "#7F2400"

AMBRA_500, AMBRA_400 = "#EBB427", "#F4D576"
ATTENZIONE_CHIARO = "#7A5400"

VERDE_700, VERDE_600, VERDE_500 = "#1D6531", "#267C3E", "#3FA058"
ROSSO_600, ROSSO_500, ROSSO_400 = "#AE131C", "#D43031", "#E8595A"

TESTO_SU_ACCENTO = "#FDFCF7"


S1, S2, S3, S4, S5, S6, S7, S8 = 4, 8, 12, 16, 20, 24, 32, 40

RAGGIO_XS, RAGGIO_SM, RAGGIO_MD, RAGGIO_LG = 6, 10, 14, 20

T_2XS, T_XS, T_SM, T_BASE = 11, 12.5, 14, 15.5
T_LG, T_XL, T_2XL, T_3XL, T_4XL = 18, 22, 28, 38, 52

LARGHEZZA_CONTENUTO = 1280


@dataclass(frozen=True)
class Palette:
    nome: str
    sfondo: str
    sfondo_interno: str
    superficie: str
    superficie_rialzata: str
    bordo_sottile: str
    bordo: str
    bordo_forte: str
    testo: str
    testo_secondario: str
    testo_terziario: str
    accento: str
    accento_forte: str
    testo_su_accento: str
    primario: str
    primario_forte: str
    testo_su_primario: str
    successo: str
    attenzione: str
    pericolo: str
    neutro: str
    accento_tenue: str
    primario_tenue: str
    successo_tenue: str
    attenzione_tenue: str
    pericolo_tenue: str
    neutro_tenue: str
    opacita_ombra: float


def _con_trasparenza(colore: str, alfa: float) -> str:
    c = QColor(colore)
    return f"rgba({c.red()},{c.green()},{c.blue()},{alfa})"


CHIARA = Palette(
    nome="chiaro",
    sfondo=N_100, sfondo_interno=N_200, superficie=N_0, superficie_rialzata=N_0,
    bordo_sottile="#D5D8DB", bordo="#C3C7CC", bordo_forte="#9DA2A8",
    testo=N_950, testo_secondario=N_700, testo_terziario=N_600,
    accento=ARANCIO_700, accento_forte=ARANCIO_FORTE_CHIARO, testo_su_accento=TESTO_SU_ACCENTO,
    primario=PINO_700, primario_forte=PINO_800, testo_su_primario=N_0,
    successo=VERDE_700, attenzione=ATTENZIONE_CHIARO, pericolo=ROSSO_600, neutro=N_600,
    accento_tenue=_con_trasparenza(ARANCIO_600, 0.12),
    primario_tenue=_con_trasparenza(PINO_600, 0.10),
    successo_tenue=_con_trasparenza(VERDE_600, 0.12),
    attenzione_tenue=_con_trasparenza(AMBRA_500, 0.22),
    pericolo_tenue=_con_trasparenza(ROSSO_600, 0.12),
    neutro_tenue=_con_trasparenza(N_950, 0.06),
    opacita_ombra=0.14,
)

SCURA = Palette(
    nome="scuro",
    sfondo=N_950, sfondo_interno=N_SFONDO_INTERNO_SCURO, superficie=N_850, superficie_rialzata=N_800,
    bordo_sottile="#272F38", bordo="#343C45", bordo_forte="#484F58",
    testo=N_50, testo_secondario=N_300, testo_terziario=N_400,
    accento=ARANCIO_500, accento_forte=ARANCIO_600, testo_su_accento=N_950,
    primario=PINO_500, primario_forte=PINO_600, testo_su_primario=N_950,
    successo=VERDE_500, attenzione=AMBRA_500, pericolo=ROSSO_400, neutro=N_400,
    accento_tenue=_con_trasparenza(ARANCIO_500, 0.16),
    primario_tenue=_con_trasparenza(PINO_500, 0.16),
    successo_tenue=_con_trasparenza(VERDE_500, 0.16),
    attenzione_tenue=_con_trasparenza(AMBRA_500, 0.16),
    pericolo_tenue=_con_trasparenza(ROSSO_500, 0.18),
    neutro_tenue=_con_trasparenza(N_50, 0.10),
    opacita_ombra=0.40,
)

STILI_STATO: Dict[str, Dict[str, object]] = {
    "fermo":        {"sfondo": "neutro_tenue",     "colore": "testo_terziario", "lampeggia": False},
    "normale":      {"sfondo": "successo_tenue",   "colore": "successo",        "lampeggia": False},
    "osservazione": {"sfondo": "attenzione_tenue", "colore": "attenzione",      "lampeggia": True},
    "allerta":      {"sfondo": "accento_tenue",    "colore": "accento",         "lampeggia": True},
    "guasto":       {"sfondo": "pericolo_tenue",   "colore": "pericolo",        "lampeggia": False},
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
    # letta a ogni aggiornamento della barra di stato: senza cache sarebbe un
    # accesso al registro ogni 3 secondi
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
        # il nome più corto: Qt registra "IBM Plex Sans Medium" come famiglia a sé
        base = min(sorted(nomi), key=len)
        return f"'{base}', {ripiego}"

    return Tipografia(
        serif=_scegli("serif", _RIPIEGO_SERIF),
        sans=_scegli("sans", _RIPIEGO_SANS),
        mono=_scegli("mono", _RIPIEGO_MONO),
    )


def imposta_spaziatura(widget: QWidget, em: float) -> None:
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
    colore.setAlphaF(min(0.85, palette.opacita_ombra * fattore))
    effetto.setColor(colore)
    widget.setGraphicsEffect(effetto)


def foglio_qss(p: Palette, tipo: Tipografia) -> str:
    freccia_su = _url(CARTELLA_RISORSE / "freccia_su.png")
    freccia_giu = _url(CARTELLA_RISORSE / "freccia_giu.png")
    return f"""
    /* -- base --------------------------------------------------------------
       NIENTE `background` qui dentro: si applicherebbe anche a ogni QLabel,
       che in Qt è trasparente per natura, e ogni testo finirebbe dentro un
       rettangolo opaco. Lo sfondo si dichiara per widget, sotto. */
    QWidget {{
        color: {p.testo};
        font-family: {tipo.sans};
        font-size: {T_SM}px;
    }}
    QMainWindow, QWidget#Root, QStackedWidget {{ background: {p.sfondo}; }}
    QLabel {{ background: transparent; }}
    QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QToolTip {{
        background: {p.testo};
        color: {p.sfondo};
        border: none;
        padding: {S2}px {S3}px;
        border-radius: {RAGGIO_XS}px;
        font-size: {T_XS}px;
    }}

    /* -- barra laterale ---------------------------------------------------
       Pattern nativo desktop: navigazione verticale, non i tab orizzontali
       del web. Colore primario: identità del progetto. */
    QFrame#BarraLaterale {{
        background: {p.superficie};
        border: none;
        border-right: 1px solid {p.bordo_sottile};
    }}
    QLabel#Logo {{
        font-family: {tipo.serif};
        font-size: {T_XL}px;
        font-weight: 600;
        color: {p.primario};
    }}
    QLabel#LogoSottotitolo {{
        color: {p.testo_terziario};
        font-size: {T_2XS}px;
    }}
    QPushButton#PulsanteNavigazione {{
        text-align: left;
        padding: {S3}px {S4}px;
        border: none;
        border-radius: {RAGGIO_SM}px;
        color: {p.testo_secondario};
        font-size: {T_SM}px;
        font-weight: 500;
        background: transparent;
    }}
    QPushButton#PulsanteNavigazione:hover {{
        background: {p.sfondo_interno};
        color: {p.testo};
    }}
    QPushButton#PulsanteNavigazione:focus {{
        border: 2px solid {p.primario};
        padding: {S3 - 2}px {S4 - 2}px;
    }}
    QPushButton#PulsanteNavigazione:checked {{
        background: {p.primario_tenue};
        color: {p.primario};
        font-weight: 600;
    }}
    QLabel#Postazione {{
        color: {p.testo_terziario};
        font-size: {T_2XS}px;
    }}

    /* -- barra di stato ----------------------------------------------------
       L'elemento più importante dell'interfaccia: fissa sopra ogni
       schermata, deve leggersi dall'altra parte della stanza. Lo sfondo e il
       colore del titolo li imposta barra_stato.py: sono gli unici due valori
       che cambiano con lo stato. */
    QFrame#BarraStato {{
        border: none;
        border-bottom: 1px solid {p.bordo_sottile};
    }}
    QLabel#BarraStatoTitolo {{
        font-family: {tipo.serif};
        font-size: {T_3XL}px;
        font-weight: 600;
    }}
    QLabel#BarraStatoDescrizione {{
        font-size: {T_SM}px;
        color: {p.testo_secondario};
        border-left: 1px solid {p.bordo};
        padding-left: {S4}px;
    }}
    QLabel#BarraStatoOra {{
        font-family: {tipo.mono};
        font-size: {T_2XS}px;
        color: {p.testo_terziario};
    }}

    /* -- card ---------------------------------------------------------- */
    QFrame#Card {{
        background: {p.superficie};
        border: 1px solid {p.bordo_sottile};
        border-radius: {RAGGIO_MD}px;
    }}
    QFrame#CardInterna {{
        background: {p.sfondo_interno};
        border: 1px solid {p.bordo_sottile};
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
    QLabel#CardValore[stato="attenzione"] {{ color: {p.attenzione}; }}
    QLabel#CardValore[stato="allerta"] {{ color: {p.accento}; }}
    QLabel#CardDescrizione {{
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
        background: {p.attenzione_tenue};
        border: 1px solid {p.attenzione};
        border-radius: {RAGGIO_SM}px;
    }}
    QFrame#AvvisoGrave {{
        background: {p.pericolo_tenue};
        border: 1px solid {p.pericolo};
        border-radius: {RAGGIO_SM}px;
    }}
    QFrame#Avviso QLabel, QFrame#AvvisoGrave QLabel {{
        color: {p.testo};
        font-size: {T_XS}px;
    }}

    /* -- pulsanti ---------------------------------------------------------
       L'arancio è riservato all'azione primaria e alle allerte: è il colore
       del VAB. */
    QPushButton {{
        background: {p.superficie};
        color: {p.testo};
        border: 1px solid {p.bordo_forte};
        border-radius: {RAGGIO_SM}px;
        padding: {S2}px {S4}px;
        font-size: {T_XS}px;
        font-weight: 500;
    }}
    QPushButton:hover {{ background: {p.sfondo_interno}; border-color: {p.testo_terziario}; }}
    QPushButton:pressed {{ background: {p.bordo}; }}
    QPushButton:focus {{
        border: 2px solid {p.primario};
        padding: {S2 - 1}px {S4 - 1}px;
    }}
    QPushButton:disabled {{
        background: transparent;
        color: {p.testo_terziario};
        border-color: {p.bordo_sottile};
    }}
    QPushButton#Primario {{
        background: {p.accento};
        color: {p.testo_su_accento};
        border: 1px solid {p.accento};
        font-weight: 600;
        padding: {S3}px {S5}px;
    }}
    QPushButton#Primario:hover {{ background: {p.accento_forte}; border-color: {p.accento_forte}; }}
    QPushButton#Primario:focus {{
        border: 2px solid {p.testo_su_accento};
        padding: {S3 - 1}px {S5 - 1}px;
    }}
    QPushButton#Primario:disabled {{
        background: transparent;
        color: {p.testo_terziario};
        border-color: {p.bordo_sottile};
    }}
    QPushButton#PulsantePiccolo {{ padding: {S1}px {S3}px; font-size: {T_2XS}px; }}
    QPushButton#PulsantePiccolo:focus {{ padding: {S1 - 1}px {S3 - 1}px; }}

    /* -- campi -------------------------------------------------------- */
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background: {p.superficie};
        border: 1px solid {p.bordo_forte};
        border-radius: {RAGGIO_XS}px;
        padding: {S2}px {S3}px;
        color: {p.testo};
        selection-background-color: {p.accento};
        selection-color: {p.testo_su_accento};
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border-color: {p.primario};
    }}
    QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
        color: {p.testo_terziario};
        border-color: {p.bordo_sottile};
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
        border-left: 1px solid {p.bordo_sottile};
    }}
    QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-position: top right; }}
    QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-position: bottom right; }}
    QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
    QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
        background: {p.primario_tenue};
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
        selection-background-color: {p.primario_tenue};
        selection-color: {p.testo};
        /* qui il focus È la voce evidenziata: l'anello sarebbe doppio.
           Nella tabella e nell'indice invece serve, e infatti lì non c'è. */
        outline: none;
    }}
    QCheckBox {{ spacing: {S2}px; font-size: {T_XS}px; background: transparent; }}
    QCheckBox::indicator {{
        width: {S4}px; height: {S4}px;
        border: 1px solid {p.bordo_forte};
        border-radius: {S1}px;
        background: {p.superficie};
    }}
    QCheckBox::indicator:checked {{ background: {p.primario}; border-color: {p.primario}; }}
    QRadioButton {{ spacing: {S2}px; font-size: {T_SM}px; background: transparent; }}
    /* il bordo si somma alla larghezza: quello spesso della voce scelta va
       compensato, o il cerchio diventa un ovale più grande degli altri */
    QRadioButton::indicator {{
        width: {S4}px; height: {S4}px;
        border: 1px solid {p.bordo_forte};
        border-radius: {S4 // 2 + 1}px;
        background: {p.superficie};
    }}
    QRadioButton::indicator:checked {{
        width: {S4 - 8}px; height: {S4 - 8}px;
        border: 5px solid {p.primario};
    }}
    QLabel#EtichettaCampo {{ color: {p.testo_secondario}; font-size: {T_XS}px; }}

    /* -- tabella ------------------------------------------------------- */
    QTableView {{
        background: {p.superficie};
        alternate-background-color: {p.sfondo_interno};
        gridline-color: transparent;
        border: 1px solid {p.bordo_sottile};
        border-radius: {RAGGIO_SM}px;
        font-size: {T_XS}px;
        selection-background-color: {p.primario_tenue};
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
        border: 1px solid {p.bordo_sottile};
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
        background: {p.primario_tenue};
        color: {p.primario};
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
       non una QLabel: un selettore "QLabel#Registro" non lo selezionerebbe. */
    #Registro {{
        font-family: {tipo.mono};
        font-size: {T_2XS}px;
        color: {p.testo_secondario};
        background: {p.sfondo_interno};
        border: 1px solid {p.bordo_sottile};
        border-radius: {RAGGIO_SM}px;
        padding: {S2}px;
    }}
    QFrame#Divisore {{
        background: {p.bordo_sottile};
        border: none;
        max-height: 1px; min-height: 1px;
    }}
    QLabel#RigaStato {{
        color: {p.testo_secondario};
        font-family: {tipo.mono};
        font-size: {T_2XS}px;
    }}
    QLabel#PieDiPagina {{ color: {p.testo_terziario}; font-size: {T_2XS}px; }}

    /* -- procedure a passi: installazione e configurazione guidata ------- */
    QLabel#TitoloPagina {{
        font-family: {tipo.serif};
        font-size: {T_2XL}px;
        font-weight: 600;
        color: {p.testo};
    }}
    QLabel#SottotitoloPagina {{ font-size: {T_BASE}px; color: {p.testo_secondario}; }}
    QLabel#Passo {{
        color: {p.testo_terziario};
        font-size: {T_SM}px;
        padding: {S2}px {S3}px;
        border-left: 2px solid transparent;
        border-radius: 0px;
    }}
    QLabel#Passo[stato="completato"] {{ color: {p.testo_secondario}; }}
    QLabel#Passo[stato="attivo"] {{
        color: {p.primario};
        font-weight: 600;
        background: {p.primario_tenue};
        border-left: 2px solid {p.primario};
    }}
    QLabel#VoceTitolo {{ font-size: {T_SM}px; font-weight: 600; color: {p.testo}; }}
    QLabel#VoceTesto {{ font-size: {T_XS}px; color: {p.testo_secondario}; }}
    QLabel#NotaCampo {{ font-size: {T_XS}px; color: {p.testo_terziario}; }}
    QLabel#NotaCampo[esito="errore"] {{ color: {p.pericolo}; }}
    QLabel#NotaCampo[esito="ok"] {{ color: {p.successo}; }}
    QLabel#FileInEstrazione {{
        font-family: {tipo.mono};
        font-size: {T_2XS}px;
        color: {p.testo_terziario};
    }}
    QProgressBar {{
        background: {p.sfondo_interno};
        border: 1px solid {p.bordo_sottile};
        border-radius: {S1}px;
        min-height: 10px; max-height: 10px;
        font-size: 1px;
        color: transparent;
    }}
    QProgressBar::chunk {{ background: {p.primario}; border-radius: {S1 - 1}px; }}
    QFrame#BarraPulsanti {{
        background: {p.superficie};
        border: none;
        border-top: 1px solid {p.bordo_sottile};
    }}
    QLabel#Miniatura {{
        background: {p.sfondo_interno};
        border: 1px solid {p.bordo_sottile};
        border-radius: {RAGGIO_SM}px;
    }}
    """


def colori_stato(p: Palette, classe: str) -> Dict[str, object]:
    voce = STILI_STATO.get(classe, STILI_STATO["fermo"])
    return {
        "sfondo": getattr(p, str(voce["sfondo"])),
        "testo": getattr(p, str(voce["colore"])),
        "lampeggia": bool(voce["lampeggia"]),
    }
