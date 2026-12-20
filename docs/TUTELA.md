# Tutela di VESTA

Cosa protegge oggi il progetto pubblico, cosa no, e cosa resta da decidere.

## Cosa è tutelato e come

| cosa | come | dove |
|---|---|---|
| il codice resta libero | AGPL-3.0-only: chi distribuisce VESTA, anche modificata o come servizio in rete, deve dare il sorgente con la stessa licenza | `LICENSE` |
| il nome dell'autore | termine aggiuntivo 7(b): gli avvisi di copyright e "Basato su VESTA di Tommaso Pieri" con il link restano nei sorgenti, nella Guida e nella documentazione ripresa | `ECCEZIONE_AGPL.md` |
| l'origine | termine 7(c): vietato spacciare un'opera derivata per VESTA o per lavoro interamente proprio; una versione modificata va marcata come diversa | `ECCEZIONE_AGPL.md` |
| nome e logo | termine 7(e) e riserva del marchio: un fork usa un altro nome e un altro logo | `TRADEMARKS.md` |
| gli avvisi nei file | ogni sorgente ha copyright, licenza SPDX e il rimando ai termini aggiuntivi | intestazioni `.py` |
| gli avvisi nel programma | la Guida mostra licenza e attribuzione; la cartella del programma contiene i testi delle licenze; una prova controlla entrambe le cose | `vesta/nativa/guida_contenuto.py`, `VESTA.spec` |
| la possibilità di cambiare licenza | i contributi esterni si uniscono solo con il CLA, che permette di ridistribuirli con altre licenze | `CONTRIBUTING.md` |
| l'installatore autentico | l'unica fonte è la pagina dei rilasci, con l'impronta SHA-256 nelle note | README, `.github/workflows/prove.yml` |
| la citazione | chi cita VESTA trova autore e versione | `CITATION.cff` |

I termini aggiuntivi valgono dalla versione che li contiene. Chi viola licenza o
termini perde i diritti della licenza (sezione 8 della AGPL).

## Cosa non si può impedire

- Con il repository pubblico **chiunque può leggere, scaricare, usare, modificare
  e ridistribuire** il codice, senza avvisare l'autore, purché rispetti la AGPL e
  i termini aggiuntivi. Chiedere di essere avvisati si può solo come richiesta
  (README), non come obbligo: la AGPL non ammette restrizioni ulteriori.
- **Le versioni già pubblicate restano AGPL per sempre**, con i termini che
  avevano: le versioni fino alla 2.1.1-alpha non hanno i termini 7(b), 7(c) e
  7(e).
- Finché VESTA distribuisce i pesi Pyronear (AGPL), **non può passare a una
  licenza chiusa**.
- Le idee e il funzionamento non sono protetti dal diritto d'autore: qualcuno può
  scrivere da zero un programma che fa la stessa cosa.
- Far rispettare licenza e termini contro chi li viola richiede di agire
  personalmente, con una diffida o in giudizio.

## Prossimi passi

- [#57](https://github.com/Eyx077/VESTA/issues/57) Decidere se tornare a
  repository privato
- [#58](https://github.com/Eyx077/VESTA/issues/58) Addestrare pesi propri non
  AGPL, condizione per una licenza diversa
- [#59](https://github.com/Eyx077/VESTA/issues/59) Scegliere la licenza delle
  versioni future
- [#60](https://github.com/Eyx077/VESTA/issues/60) Firma digitale
  dell'installatore
- [#61](https://github.com/Eyx077/VESTA/issues/61) Compilazione e attestazione
  dell'installatore nella CI
- [#62](https://github.com/Eyx077/VESTA/issues/62) Registrazione del marchio
- [#63](https://github.com/Eyx077/VESTA/issues/63) Prova di data certa
  dell'opera
