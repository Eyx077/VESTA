# A che punto è VESTA

Aggiornata al 13/12/2026.

## Cos'è

Un programma per Windows che guarda le telecamere fisse puntate sul bosco e
avvisa il gruppo Telegram della VAB sez. C.M. quando vede il fumo di un incendio.
Funziona su un PC normale, senza scheda grafica e senza cloud.

La rete neurale è di Pyronear, un'associazione francese. Il lavoro di VESTA è
tutto il resto: leggere le telecamere, confermare il fumo nel tempo, mandare i
messaggi, restare acceso da solo.

## Cosa funziona

- **Il rilevamento**: 22 incendi reali su 30, nessun falso allarme su 20 ore
  senza incendi ([MISURE.md](MISURE.md)).
- **La postazione**: installatore, configurazione guidata, avvio e accesso
  automatico, rapporto giornaliero, copia di sicurezza, fino a sei telecamere.
- **Il programma di installazione** si scarica dai
  [rilasci](https://github.com/Eyx077/VESTA/releases). Il codice è AGPL-3.0-only.

## Cosa manca

- **La telecamera vera**: va comprata, ed è la decisione che blocca la stagione
  ([TELECAMERA.md](TELECAMERA.md)).
- **La prova con chi non è tecnico**: installare e configurare da soli, con la
  scheda [PROVA_VOLONTARIO.md](PROVA_VOLONTARIO.md).
- **I nomi con `_` o `*`** (`crinale_nord`): Telegram può rifiutare il messaggio,
  e l'allerta non arriva. Fino alla correzione si usano nomi con spazi.
- **Limiti che restano**: niente allerte di notte e in bianco e nero, 8 incendi
  su 30 non riconosciuti.

Cosa si fa adesso, con chi lo fa e la scadenza: la [bacheca](https://github.com/users/Eyx077/projects/1).

## Come si lavora

- Una sessione di Claude Code per attività, in cloud o sul PC, che comincia da
  questo file. Il PC serve a quello che il cloud non può fare: il programma
  installato, l'accesso automatico, la telecamera della sede, le finestre su
  Windows ([SVILUPPO.md](SVILUPPO.md)).
- Ogni lavoro passa da una pull request: Claude la apre, GitHub esegue le prove,
  Tommaso la unisce.
- Una nuova versione si pubblica con `/rilascio`.

## Dove sta ogni cosa

| cosa | dove |
|---|---|
| installare e usare VESTA | [README](../README.md) |
| cose da fare | [bacheca](https://github.com/users/Eyx077/projects/1) |
| stagioni 2027 e rischi | [ROADMAP.md](ROADMAP.md) |
| misure e numeri | [MISURE.md](MISURE.md), file in `misure/` |
| funzionamento, programma compilato, licenze | [TECNICA.md](TECNICA.md) |
| cosa è tutelato e cosa no, prossimi passi | [TUTELA.md](TUTELA.md) |
| telecamera da comprare | [TELECAMERA.md](TELECAMERA.md) |
| telecamera pubblica di Montalbano | [FIREWEB.md](FIREWEB.md) |
| regole per lo sviluppo con Claude | [CLAUDE.md](../CLAUDE.md), `.claude/rules/`, `.claude/skills/` |
| il programma | `vesta/` (motore), `vesta/nativa/` (finestre) |
| strumenti di misura e compilazione | `strumenti/` |
| prove automatiche | `prove/test_vesta.py` |
| dati, impostazioni, storico | `%USERPROFILE%\VESTA-dati`, da sorgente `%USERPROFILE%\VESTA-sviluppo` |
