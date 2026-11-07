# Sviluppo sul PC

Il PC serve a quello che il cloud non può fare: provare il programma installato,
l'accesso automatico e la disinstallazione, collegare la telecamera nella rete
della sede, vedere le finestre su Windows. Codice e prove si possono fare in
entrambi i posti; le misure lunghe si fanno in cloud (skill `misura-benchmark`).

## Preparare il PC, una volta

1. Installare tre programmi:
   - **Git per Windows** (https://git-scm.com/download/win): gli hook del
     progetto, compreso quello che blocca i commit con credenziali, girano con
     la sua Git Bash;
   - **Python 3.12 a 64 bit** da python.org, non quello del Microsoft Store,
     spuntando *Add python.exe to PATH*: altrimenti `python` apre il Microsoft
     Store invece di eseguire VESTA;
   - **l'app desktop di Claude** (https://claude.ai/download).
2. Da un terminale, in una cartella **fuori da OneDrive**:
   ```
   git clone https://github.com/Eyx077/VESTA.git
   cd VESTA
   py -3.12 vesta.py sviluppo
   ```
   Il comando crea l'ambiente `.venv`, installa le librerie del lock (le stesse
   del programma compilato), crea `%USERPROFILE%\VESTA-sviluppo`, scarica i pesi
   ed esegue le prove. Alla fine mostra una tabella: se un passo non riesce dice
   perché, e basta rilanciarlo, perché i passi già fatti non si ripetono.
3. Nell'app di Claude, in Claude Code, aprire la cartella `VESTA` e confermare che
   ci si fida: senza conferma le impostazioni e gli hook del progetto non si
   applicano.

## Cosa cambia rispetto al cloud

- **Da sorgente VESTA usa `%USERPROFILE%\VESTA-sviluppo`**, mai la `VESTA-dati`
  della VESTA installata, e si apre anche mentre quella è aperta. Non serve
  impostare `VESTA_DATI`, e **non va impostata con `setx`** o nelle variabili
  d'ambiente di Windows: varrebbe anche per la VESTA installata, che al riavvio
  partirebbe senza telecamere né token. `vesta.py sviluppo` lo controlla e si ferma.
- `python vesta.py ...`, e così gli script delle skill, passano da soli al Python
  della `.venv`, dove stanno le librerie: non serve attivarla, né per chi scrive
  nel terminale né per Claude. Se la `.venv` si rompe o è di un altro Python, si
  cancella la cartella e si rilancia `py -3.12 vesta.py sviluppo`.
- **Niente lavori più lunghi di mezz'ora**: un benchmark o una registrazione del
  rilevatore si lanciano in cloud. Se servono qui, prima Windows va impostato per
  non andare in sospensione.
- Una sessione per attività, che comincia con:
  ```
  Leggi docs/STATO.md. Lavoriamo su: <attività>. Ramo nuovo da master, PR in bozza alla fine.
  ```
  Fra cloud e PC passa il ramo su GitHub, non la conversazione.

## Verifica, in mezz'ora

- `py -3.12 vesta.py sviluppo` finisce con tutte le righe `ok`;
- `python vesta.py avvia --sorgente sintetica` apre la finestra
  anche con la VESTA installata aperta;
- chiedendo a Claude di committare un file con un token Telegram finto, fuori da
  `prove/`, il commit viene bloccato.
