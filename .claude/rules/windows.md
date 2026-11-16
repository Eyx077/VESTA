---
paths:
  - "vesta/accesso_automatico.py"
  - "strumenti/accesso_automatico.py"
  - "strumenti/avvio_automatico.py"
  - "vesta/installatore.py"
  - "vesta/nativa/installatore.py"
  - "vesta/nativa/pagine/impostazioni.py"
---

# Avvio con Windows

- L'avvio automatico usa `LogonTrigger`: senza accesso automatico, dopo
  un'interruzione di corrente VESTA non parte.
- `accesso-automatico --configura` verifica la password con `LogonUserW` prima
  di scriverla, la salva come segreto LSA `DefaultPassword` e cancella dal
  registro `DefaultPassword` in chiaro e `AutoLogonCount`. Per i permessi si
  rilancia con `runas` passando `--utente`. Chiede la password con una finestra
  Qt, perché `VESTA.exe` non ha console.
- La password non compare mai in log, eccezioni o argomenti di processo.
- La disinstallazione propone di disattivare l'accesso automatico solo se è
  attivo per l'utente della postazione, e controlla che VESTA sia chiusa prima
  di chiedere i permessi. Il modo senza interfaccia non lo esegue (resterebbe
  fermo sulla richiesta UAC).
