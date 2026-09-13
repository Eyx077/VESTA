# Rotta per l'estate 2027

Traguardo: una postazione che sorveglia il bosco alla prossima stagione degli
incendi. Oggi VESTA gira su un portatile e non c'e' nessuna telecamera vera.

Versione a schermo, con le stesse cose: https://claude.ai/code/artifact/fae1e5fe-46a0-4fc9-b1d6-ea7c8fa960cf

---

## Il prossimo lavoro

**Capire perche' il Modello B scarta i dieci incendi che la rete vede.**

La misura del 13/09/2026 (`misure/baseline_30.csv`, colonne `scartati_fermo`,
`scartati_da_B`, `confermati`) dice dove muoiono i dodici mancati: uno non
produce mai niente, uno non arriva mai a K=3 nella stessa cella, **dieci
arrivano a B e B li scarta tutti**. Quello che le colonne non dicono e' il
motivo: punteggio sotto `soglia_verifica_b` (0,55), oppure `statico`, cioe'
variazione troppo piccola. Sono due cose diverse e portano a due correzioni
diverse.

Si guarda una sequenza alla volta:

```
python vesta.py collauda --incendio "%USERPROFILE%\VESTA-dati\figlib\20220405-fire-in-Fallbrook-rm-s-mobo-m" --ignizione auto --json esiti.json
```

Le dieci in ordine di quanto B scarta:

```
20220405 rm-s   76      20240908 rm-e   15
20200806 om-n   60      20191005 bm-e   13
20190715 lo-s   52      20250804 bi-w   12
20180813 mg-w   36      20200202 hp-w    3
20260319 mpo-w  16      20200601 pi-e   15
```

**Da non fare prima di aver guardato:** abbassare `soglia_verifica_b`. Anche i
18 incendi *rilevati* hanno in media 23,3 gruppi scartati da B, contro 24,8 dei
mancati: B scarta tanto in tutti e due i casi, e la differenza e' che nei
rilevati qualcosa alla fine passa. Abbassare la soglia a intuito e' lo stesso
errore della K alzata a 6 senza misurare, che costava meta' degli incendi.

Ogni modifica si confronta con `python vesta.py benchmark --predefinita
--confronta misure/baseline_30.csv` (90 minuti su un i5-12400F).

---

## Le stagioni

Il calendario e' la risorsa scarsa, non il tempo di calcolo. I dodici incendi
si analizzano in una settimana in qualunque momento, le sequenze sono gia' sul
disco. La nebbia di dicembre sul versante si raccoglie a dicembre.

### Autunno 2026 (set-nov) -- Capire i dodici

- [x] Rimisurare la baseline coi valori di fabbrica (13/09: zero differenze
      rispetto al 2 settembre, parametri allegati)
- [ ] Perche' B dice no: punteggio o `statico`, sequenza per sequenza
- [ ] Misurare o dichiarare non misurate `SOVRAPPOSIZIONE_IMMOBILE = 0,92` e
      `scadenza_verifica_b = 5`
- [ ] Rifare il confronto tiling alla soglia di serie, non a 0,05

**Fatto se:** so su cosa lavorare invece di indovinare.

### Inverno 2026-27 (dic-feb) -- L'occhio

- [ ] Comprare e montare la telecamera (`docs/TELECAMERA.md`)
- [ ] Corrente, rete, il PC in sede col pacchetto compilato
- [ ] VESTA accesa con `invio_reale` spento: guarda, registra, non avvisa
- [ ] Il catalogo dei falsi positivi del versante: nebbia, camini, foschia in
      controluce, polvere, ragnatele sull'obiettivo
- [ ] Le zone da ignorare: strada bianca, case, ciminiere

**Fatto se:** ci sono tre mesi di cielo vero registrati e l'elenco scritto di
cosa ha fatto sbagliare VESTA, con quante volte.

### Primavera 2027 (mar-mag) -- Fidarsi

- [ ] Tarare soglie, maschere e persistenza su quei negativi, rimisurando
      FIgLib a ogni giro
- [ ] Applicare quello che e' uscito dai dodici
- [ ] Gli abbruciamenti autorizzati *sono* fumo: finestra oraria o zona
- [ ] Allerte accese verso **una** persona sola, che le verifica tutte
- [ ] Scrivere alla squadra cosa VESTA non fa

**Fatto se:** una settimana senza un falso allarme, con una persona che ci ha
messo la faccia su ogni messaggio arrivato.

### Estate 2027 (giu-set) -- In servizio

- [ ] Allerte al gruppo
- [ ] Blackout: avvio automatico provato staccando la corrente davvero
- [ ] Firmare il codice, o scrivere le istruzioni per SmartScreen
- [ ] Chi guarda la postazione quando chi l'ha costruita non c'e'
- [ ] A fine stagione: quante allerte vere, quante false, quanti incendi che
      VESTA non ha visto e qualcun altro si'

**Fatto se:** la squadra e' uscita almeno una volta su un'allerta di VESTA, e a
fine stagione c'e' il verbale coi numeri veri.

---

## Cosa puo' far saltare il piano

**La taratura di B potrebbe non bastare.** Lo scenario peggiore -- la rete che
proprio non li vede -- riguarda uno su dodici, quindi c'e' margine. Quanto
margine non si sa ancora, e tarare B senza rimettere in piedi i falsi allarmi
e' il lavoro vero.

**Di notte VESTA e' cieca e non c'e' niente da correggere:** senza luce il fumo
non si vede, e diversi inneschi dolosi sono notturni. Alla squadra va detto a
dicembre, non a luglio.

**Nessuno ha ancora comprato la telecamera.** Tutto quello che sta da dicembre
in poi aspetta quella decisione, e non e' una decisione tecnica.
