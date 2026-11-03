# Sviluppo su un PC locale

> **Rinviato (03/11/2026).** Il primo passaggio al PC locale si è rotto, e per
> ora si sviluppa solo in sessioni cloud di Claude Code. Questa guida resta come
> base per quando si riproverà, e va ripresa e semplificata prima di usarla.

Come preparare un computer Windows per lavorare su VESTA da sorgente, con Claude
Code, senza toccare la VESTA installata sullo stesso computer. Su Linux o macOS i
passi sono gli stessi, con `python3` al posto di `py -3.12` e `export` al posto di
`set`.

## 1. Programmi

- **Git per Windows** (https://git-scm.com/download/win). Contiene Git Bash, che
  Claude Code usa per il terminale e per gli hook del progetto. Senza Git Bash
  l'hook che blocca i commit con dati o credenziali non parte.
- **Python 3.12 a 64 bit** da python.org, con il programma di avvio `py`. Non la
  versione del Microsoft Store. Il lock delle librerie è calcolato per la 3.12.
- **Claude Code**: istruzioni in https://code.claude.com/docs/en/setup.

## 2. Il repository e l'ambiente Python

Da un terminale (cmd):

```
git clone https://github.com/Eyx077/VESTA.git
cd VESTA
git switch sviluppo/autunno-2026
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --require-hashes -r requisiti-windows.lock.txt
```

Il lock installa esattamente le versioni del programma compilato, PyInstaller
compreso. `python vesta.py installa` usa invece gli intervalli di
`requisiti.txt`, e può installare versioni diverse da quelle del pacchetto.

## 3. Una cartella dati separata

Da sorgente VESTA usa `%USERPROFILE%\VESTA-dati`, la stessa cartella della VESTA
installata, con `config.json` (token Telegram, password delle telecamere), lo
storico e le immagini. Lo sviluppo deve usarne un'altra:

```
mkdir %USERPROFILE%\VESTA-sviluppo
```

Per Claude Code, il file `.claude\settings.local.json` nel clone. Git lo ignora,
quindi resta solo su questo computer:

```json
{
  "env": {
    "VESTA_DATI": "C:\\Users\\<nome utente>\\VESTA-sviluppo"
  }
}
```

Per un terminale aperto a mano, solo in quella finestra:

```
set VESTA_DATI=%USERPROFILE%\VESTA-sviluppo
```

**Non usare `setx`.** Renderebbe la variabile permanente per tutti i programmi,
VESTA installata compresa. Al riavvio successivo quella VESTA partirebbe dalla
cartella di sviluppo, senza telecamere né token, e la postazione smetterebbe di
sorvegliare senza che nessuno se ne accorga.

## 4. Pesi e prove

```
python vesta.py scarica --pesi
python vesta.py prove
```

Il riferimento delle prove su Windows è in `CLAUDE.md`, e il codice di uscita
deve essere 0.

`python vesta.py avvia --sorgente sintetica` apre l'interfaccia. Il blocco di
istanza singola vale per tutto il computer: se la VESTA installata è aperta, quella
da sorgente non parte.

## 5. Misure sulle sequenze FIgLib

Le sequenze (circa 2 GB) si scaricano da Git Bash, con i nomi della baseline:

```
SEQ=$(tail -n +2 misure/baseline_30.csv | cut -d, -f1 | tr '\n' ' ')
python vesta.py scarica --figlib $SEQ
```

Registrare le uscite del rilevatore richiede circa 2,5 ore. Lo zip preparato il
02/11/2026 nella sessione cloud ne contiene due registrazioni, da estrarre nella
cartella dati di sviluppo:

- `cache-rilevatore`: senza tasselli, cioè con il valore predefinito, su tutte e
  30 le sequenze;
- `cache-tasselli`: con i tasselli, 28 sequenze su 30;
- `misure-esplorative`: i CSV delle varianti provate il 02/11, solo come
  documentazione.

Contengono solo le uscite del rilevatore e l'impronta dei parametri, niente
credenziali. Dopo l'estrazione deve esistere
`%USERPROFILE%\VESTA-sviluppo\cache-rilevatore\impronta.json`.

Prima verifica:

```
python vesta.py benchmark --predefinita --da-cache --csv %TEMP%\verifica.csv --confronta misure/baseline_30.csv
```

Deve dare "nessuna differenza su nessuna sequenza". La baseline è stata calcolata
su Linux. Se compaiono differenze, la causa probabile è la decodifica JPEG di
OpenCV, diversa fra le due piattaforme. Vanno annotate (sequenze e minuti) prima
di misurare altro, e se restano stabili si rigenera la baseline su Windows.

La procedura completa delle misure è nella skill `misura-benchmark`
(`.claude/skills/`).

## 6. Claude Code

Si avvia con `claude` dalla cartella del clone, con l'ambiente `.venv` attivo.
CLAUDE.md, le skill e gli hook si caricano da `.claude/`. La prima volta Claude
Code chiede se fidarsi della cartella: va confermato, altrimenti le impostazioni
del progetto e la variabile `VESTA_DATI` non si applicano. Gli hook sono due:
`session-start.sh`, che sul PC non fa niente, e `controlla_commit.sh`.

Una sessione cloud si può riprendere nel terminale con `claude --teleport`, con
l'albero di lavoro pulito. Arriva solo la conversazione, già riassunta: le cache e
i file temporanei della sessione cloud restano sul cloud. La documentazione non
dice se funziona su Windows nativo.

Per controllare che l'hook dei commit funzioni, chiedere a Claude Code di creare un
file con un token Telegram finto, fuori da `prove/`, e di committarlo: il commit
deve essere bloccato.

Le attività correnti sono in `docs/ROADMAP.md`, in apertura.
