---
paths:
  - "vesta/temporale.py"
---

# Filtri temporali

- La persistenza conferma anche i falsi positivi fermi. Le difese sono due:
  `_immobile()` scarta i riquadri che dopo K minuti si sovrappongono ancora
  (`SOVRAPPOSIZIONE_IMMOBILE`), e la scadenza della verifica non supera mai un
  esito `statico`. I due casi vanno tenuti separati.
- `modo_verifica` diverso da `richiesta` richiede K>=3 (`Config.errori()`),
  perché `_immobile()` valuta da tre riquadri in su. Chi cambia quel minimo
  rimisura la baseline.
- `immagine_monocromatica()` fa mostrare BIANCO E NERO: senza colore la verifica
  non rileva niente.
- Il criterio della luminosità registra e non decide. `_conferme_criterio_luminosita`
  si azzera negli stessi punti di `_conferme_consecutive`, tranne quando il
  criterio supera il veto: chi modifica uno dei due modifica l'altro.
