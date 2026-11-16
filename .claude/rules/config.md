---
paths:
  - "vesta/config.py"
---

# Configurazione

- `Config` è un dataclass. `_da_file` scarta le chiavi sconosciute e migra quelle
  rinominate (`CHIAVI_RINOMINATE`). Il salvataggio è atomico, con `.bak`.
- Un campo nuovo che riguarda sorgente, pesi o analisi va in `CHIAVI_RIAVVIO`,
  altrimenti cambiarlo non riavvia il motore.
- Un parametro misurato nuovo va in `CHIAVI_AVANZATE` (o
  `CHIAVI_AVANZATE_TELECAMERA`): solo così la pagina chiede conferma e il
  rapporto giornaliero segnala la modifica.
- La telecamera non è un campo di `Config`: c'è `telecamere: List[Telecamera]`.
  `modo_verifica` e `intervallo_secondi` di `Telecamera` valgono `None` = "come
  il valore generale". Si leggono solo con `Config.modo_verifica_di()` e
  `Config.intervallo_di()`, mai dal campo generale.
- `Config.salva(origine=...)` scrive le differenze in `modifiche.jsonl` con i
  segreti mascherati. Lo fa `salva()` perché nessun percorso lo salti, e un
  errore del registro non deve mai bloccare il salvataggio.
- `Config.carica()` può riscrivere il file (ripristina il `.bak`). Una pagina
  che deve solo leggere usa la `Config` del `Supervisore`, e mostra il
  rilevatore in esecuzione (`motore.rilevatore`), non quello che la
  configurazione caricherebbe.
- Ordine dei pesi in `percorso_pesi_configurati()`: personalizzati, poi
  `VESTA-dati/pesi`, poi `percorsi.pesi_inclusi()`. Invertirlo obbliga a
  ricompilare per cambiare modello. Senza pesi il rilevatore è simulato e lo
  stato è GUASTO.
- I pesi si scaricano a una revisione fissata con sha256 (`PESI_DISPONIBILI`):
  si cambiano insieme, e poi si rifà la baseline.
- Cambiare un valore predefinito non tocca le postazioni già configurate:
  `_da_file` conserva i valori scritti. `avvertenze()` segnala i tasselli
  ancora attivi.
- `allerte_sospese_al_buio` è per telecamera e spenta per impostazione
  predefinita.
