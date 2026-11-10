# A che punto è VESTA

Una pagina per ripartire. Aggiornata al 10/11/2026.

## Cos'è

Un programma per Windows che guarda le immagini di telecamere fisse puntate sul
bosco e avvisa il gruppo Telegram della VAB sez. C.M. quando vede il fumo di un
incendio. Un fotogramma al minuto, conferma su più minuti, foto e direzione nel
messaggio. Funziona su un PC normale, senza scheda grafica e senza cloud.

La rete neurale che riconosce il fumo non è nostra: sono i pesi di Pyronear,
un'associazione francese che fa la stessa cosa con i vigili del fuoco. Il lavoro
di VESTA è tutto quello che sta intorno: leggere le telecamere, confermare il
fumo nel tempo per non dare falsi allarmi, mandare i messaggi, restare acceso da
solo.

## Cosa funziona

- **Il rilevamento.** Su 30 incendi reali di prova ne riconosce 22, ritardo
  medio 13 minuti, nessun falso allarme su 20 ore di immagini senza incendi.
- **Il programma per la postazione.** Il programma di installazione, l'avvio
  automatico, la ripartenza dopo un'interruzione di corrente, il rapporto
  giornaliero su Telegram, la copia di sicurezza, fino a sei telecamere, la
  segnalazione manuale.
- **Le verifiche automatiche.** A ogni modifica GitHub esegue le prove su
  Windows e Linux e compila e prova il programma di installazione.

## Cosa non funziona, o manca

- **Non c'è ancora una telecamera vera.** Va comprata: [TELECAMERA.md](TELECAMERA.md)
  consiglia una Reolink RLC-811A, circa 130 euro. È la decisione che blocca tutta
  la stagione.
- **Installare e configurare è ancora difficile per chi non è tecnico.**
  - L'installatore non si scarica ancora da nessuna parte.

  È la priorità adesso. La configurazione guidata (telecamera con prova
  dell'immagine, gruppo Telegram trovato da VESTA) è pronta e va provata con una
  telecamera vera. Le impostazioni misurate sono chiuse sotto *Avanzate*, e ogni
  modifica finisce in un registro e nel rapporto giornaliero.
- **Un'allerta può andare persa.** Se la rete manca per più di 15 minuti, o il PC
  si riavvia mentre l'allerta è in coda, il messaggio non viene più reinviato e
  resta solo nello storico. È il punto 3 delle cose da fare.
- **Limiti che restano.**
  - Di notte e con immagini in bianco e nero niente allerte automatiche.
  - 8 incendi su 30 non vengono riconosciuti.

## Cosa si fa adesso

Il lavoro dell'autunno è tutto in `master`: configurazione guidata, impostazioni
protette, installatore compilato da GitHub, sviluppo sul PC con un comando. La
lista completa, in ordine di urgenza e con chi fa cosa, è in
[ROADMAP.md](ROADMAP.md). I primi punti, con gli stessi numeri:

1. **Pubblicare la 2.1.0-alpha** (Tommaso): `/rilascio` in una sessione di
   Claude, oppure su GitHub *Actions → prove → Run workflow*, ramo `master`,
   casella *rilascio* spuntata.
2. **Scegliere la posizione e ordinare la telecamera** (Tommaso): ogni settimana
   di ritardo è una settimana in meno di immagini dell'inverno.
3. **Reinviare le allerte non consegnate** (Claude).
4. **Mezz'ora sul portatile** con l'installatore pubblicato (Tommaso).
5. **Prova con un volontario** che installa da solo (Tommaso), con la scheda
   [PROVA_VOLONTARIO.md](PROVA_VOLONTARIO.md).

Poi, entro metà dicembre, la versione che va in sede con la telecamera: archivio
dei fotogrammi, esito dell'operatore sugli eventi, file per l'assistenza. Le
misure in sospeso si fanno in parallelo.

## Come si lavora

- **Si sviluppa con Claude Code, in cloud o sul PC**, una sessione per attività,
  che comincia da questo file. In cloud si fa quasi tutto, misure lunghe comprese.
  Il PC serve a quello che il cloud non può fare: il programma installato,
  l'accesso automatico, la telecamera nella rete della sede, le finestre su
  Windows. Si prepara con un comando, in [SVILUPPO.md](SVILUPPO.md).
- **Ogni lavoro passa da una pull request**: Claude apre la PR, GitHub esegue le
  prove, Tommaso la unisce.
- **Per una nuova versione:** Claude cambia il numero di versione, poi su GitHub
  si preme *Actions → prove → Run workflow* con *rilascio* spuntato. Il file
  compare in *Releases*.

## Dove sta ogni cosa

| cosa | dove |
|---|---|
| installare e usare VESTA | [README](../README.md) |
| priorità e stagione 2027 | [ROADMAP.md](ROADMAP.md) |
| tutte le misure e i loro numeri | [MISURE.md](MISURE.md), file in `misure/` |
| come funziona dentro, programma compilato, licenze | [TECNICA.md](TECNICA.md) |
| quale telecamera comprare | [TELECAMERA.md](TELECAMERA.md) |
| prova con un volontario che installa da solo | [PROVA_VOLONTARIO.md](PROVA_VOLONTARIO.md) |
| prove con la telecamera pubblica di Montalbano | [FIREWEB.md](FIREWEB.md) |
| regole e comandi per lo sviluppo con Claude | [CLAUDE.md](../CLAUDE.md), `.claude/rules/` |
| il programma | `vesta/` (motore e analisi), `vesta/nativa/` (finestre) |
| strumenti di misura e compilazione | `strumenti/` |
| prove automatiche | `prove/test_vesta.py` |
| procedure ricorrenti di Claude | `.claude/skills/` (misure, raccolta dal vivo, rilascio) |
| dati, impostazioni, storico (fuori dal repository) | `%USERPROFILE%\VESTA-dati`, da sorgente `%USERPROFILE%\VESTA-sviluppo` |
