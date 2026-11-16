# Prova con un volontario

Serve a scoprire dove si blocca chi installa VESTA senza aiuto. È l'attività
[#20](https://github.com/Eyx077/VESTA/issues/20): la prova riesce se il volontario, **senza aiuto**,
installa VESTA dal link, collega una telecamera e riceve il messaggio di prova
nel gruppo Telegram.

Questa scheda è per chi osserva. Il volontario ha solo il link e il
[README](../README.md).

## Prima della prova

- **Un PC Windows 10 o 11 senza VESTA**, oppure un utente Windows nuovo su un PC
  qualsiasi. Non il PC di chi sviluppa: lì le cose funzionano per abitudine.
- **Il link** all'ultima versione:
  <https://github.com/Eyx077/VESTA/releases/latest>. Se il volontario non ha
  accesso al repository, il file `VESTA-<versione>-setup.exe` su una chiavetta.
- **La telecamera:**
  - la Reolink, se c'è, accesa e in rete, con indirizzo IP, utente e password
    scritti su un foglio;
  - altrimenti la *Telecamera pubblica del Montalbano*, che è una delle scelte
    della configurazione guidata.
- **Un gruppo Telegram di prova**, con il volontario dentro. Il bot lo crea lui
  con @BotFather, seguendo il README.
- Un orologio e questa scheda stampata.

Durante la prova chi osserva **non risponde alle domande**: le scrive. Se il
volontario è fermo da dieci minuti, lo aiuta e lo annota.

## I compiti, in ordine

Per ogni compito annotare il tempo, dove si ferma e cosa chiede. Annotare anche
cosa sbaglia senza accorgersene, per esempio salta un passo o preme il pulsante
sbagliato.

| | compito | riuscito da solo? | minuti | dove si è fermato, cosa ha chiesto |
|---|---|---|---|---|
| 1 | scaricare il programma di installazione e superare "Windows ha protetto il PC" | | | |
| 2 | installare, lasciando spuntate *Avvia VESTA all'accesso a Windows* e *Accedi a Windows automaticamente*: alla fine Windows chiede i permessi e la password | | | |
| 3 | configurazione guidata, telecamera: **Prova la telecamera** mostra l'immagine | | | |
| 4 | configurazione guidata, direzione: indica dove guarda la telecamera, o la rimanda | | | |
| 5 | configurazione guidata, Telegram: **Controlla**, **Trova il gruppo**, **Invia messaggio di prova** | | | |
| 6 | **Salva e avvia**: la barra in alto passa a IN AVVIO e poi a NORMALE (di notte BUIO) | | | |
| 7 | il messaggio di prova è arrivato nel gruppo | | | |
| 8 | in Impostazioni, sotto **Mostra impostazioni avanzate**, cambiare una soglia e premere **Salva**: compare la conferma? la modifica è nel registro in fondo? | | | |
| 9 | riavviare il PC senza toccare niente: Windows entra da solo, VESTA riparte e arriva il messaggio della ripartenza? | | | |
| 10 | disinstallare da Impostazioni di Windows, App installate, lasciando spuntata *Disattiva anche l'accesso automatico a Windows* | | | |

Dopo il compito 8 si rimette la soglia com'era con **Ripristina i valori
consigliati** e **Salva**.

## Domande alla fine

- Cosa è stato più difficile?
- C'è un passo in cui non sapevi se avevi fatto la cosa giusta?
- Lasceresti VESTA accesa in sede così com'è?

## Cosa portare a Claude

- la tabella compilata e le risposte;
- le fotografie o le schermate dei punti in cui il volontario si è fermato;
- dalla cartella `VESTA-dati` del PC di prova, `vesta.log` e `modifiche.jsonl`,
  nei quali password e token sono mascherati.

**Mai `config.json`**: contiene il token del bot e la password della
telecamera. Se serve sapere un'impostazione, la si legge nella finestra.

Ogni blocco diventa una correzione. Poi si pubblica la 2.1.1-alpha e si ripete la
prova con un altro volontario.
