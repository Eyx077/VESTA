---
paths:
  - "vesta/accesso_automatico.py"
  - "strumenti/accesso_automatico.py"
  - "strumenti/avvio_automatico.py"
  - "vesta/installatore.py"
  - "vesta/nativa/installatore.py"
  - "vesta/nativa/pagine/impostazioni.py"
  - "**/*.bat"
---

# Avvio con Windows

**L'avvio automatico non basta senza l'accesso automatico a Windows.**
L'attività pianificata usa `LogonTrigger`: dopo un'interruzione di corrente il
PC resta alla password e VESTA non parte. `accesso-automatico --configura`
(`vesta/accesso_automatico.py`, `strumenti/accesso_automatico.py`) lo attiva
così:
- verifica la password con `LogonUserW` **prima** di scrivere, perché una password
  sbagliata lascerebbe Windows alla schermata di accesso, cioè il guasto da
  correggere;
- salva la password come segreto LSA `DefaultPassword`, come Autologon di
  Microsoft, e cancella dal registro `DefaultPassword` in chiaro e `AutoLogonCount`;
- quando servono i permessi si rilancia con `runas` passando `--utente`, perché il
  processo elevato può appartenere all'amministratore e non all'utente della
  postazione;
- chiede la password con una finestra Qt, perché `VESTA.exe` non ha console.

La password non deve comparire in log, eccezioni o argomenti di processo: una
prova lo verifica. Dalla finestra si configura e si disattiva in Impostazioni →
Avvio con Windows, con lo stesso comando elevato. La disinstallazione propone di
disattivarlo (`domanda_accesso_automatico`), ma solo se è attivo per l'utente
della postazione: uno configurato per un altro utente non l'ha attivato VESTA.
Controlla che VESTA sia chiusa **prima** della richiesta dei permessi, altrimenti
si fermerebbe dopo aver già tolto l'accesso automatico. Il modo senza
interfaccia dell'installatore (CI, `compila`) non lo esegue, perché resterebbe fermo sulla richiesta UAC. Il rapporto giornaliero
segnala l'accesso automatico non pronto.

**`VESTA.bat` richiede CRLF e solo caratteri ASCII.** Con fine riga LF `cmd`
spezza i blocchi fra parentesi ed esegue frammenti di riga; con caratteri
accentati il parser tronca le righe. `.gitattributes` lo protegge con
`*.bat -text`.
