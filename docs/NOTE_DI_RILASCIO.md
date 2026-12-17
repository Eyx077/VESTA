VESTA è ora software libero con licenza AGPL-3.0: il codice sorgente di questa versione è nel tag `v2.1.1-alpha` di [Eyx077/VESTA](https://github.com/Eyx077/VESTA).

Chi aggiorna dalla 2.0.11 ritrova impostazioni, storico e immagini: basta eseguire il nuovo programma di installazione. Le novità per chi è già configurato sono in fondo.

**Si configura da sola, al primo avvio.** Una finestra guida in cinque passi:
- **Telecamera.** Per una Reolink bastano indirizzo IP, utente e password. **Prova la telecamera** mostra l'immagine ricevuta e, se non riesce, dice perché: IP che non risponde, RTSP spento, password sbagliata.
- **Direzione.** Si indica dove guarda la telecamera.
- **Telegram.** **Trova il gruppo** trova da solo il gruppo della squadra, senza cercare il Chat ID. **Invia messaggio di prova** conferma che le allerte arrivano.

Finché la configurazione non è completata la sorveglianza resta ferma: prima VESTA sorvegliava la webcam del PC.

**Le impostazioni misurate sono protette.** Soglie, intervallo e verifica temporale sono stati misurati su 30 incendi reali e ora stanno sotto **Mostra impostazioni avanzate**:
- prima di salvarle VESTA chiede conferma;
- **Ripristina i valori consigliati** le riporta tutte indietro;
- ogni modifica alle impostazioni finisce in un registro, con l'utente di Windows che l'ha fatta;
- il rapporto giornaliero su Telegram la segnala, con ⚠️ se riguarda un valore misurato o lo spegnimento delle allerte.

**Avvio con Windows si gestisce dalla finestra.** In Impostazioni si vedono e si cambiano l'avvio automatico di VESTA e l'accesso automatico a Windows. Durante l'installazione l'avvio automatico è già spuntato: su un PC personale va tolto. La disinstallazione propone di disattivare l'accesso automatico, che altrimenti lascerebbe il PC entrare senza password.

**Più incendi riconosciuti.** L'analisi a tasselli ora è spenta per impostazione predefinita. Su 30 incendi reali VESTA ne riconosce 22 invece di 19, sempre senza falsi allarmi, e con un tredicesimo del calcolo.

**Riparte da sola dopo un'interruzione di corrente.** Windows entra senza password, VESTA riparte e manda su Telegram quanto è rimasta ferma.

**Si accorge prima dei guasti.**
- Prima della prima immagine la barra mostra IN AVVIO, e GUASTO se l'immagine non arriva.
- Un servizio esterno come Healthchecks.io può avvisare entro pochi minuti se il PC si spegne.
- Ogni giorno VESTA salva una copia di storico e impostazioni.

**Ogni telecamera ha le sue regole.** Verifica temporale, intervallo e sospensione delle allerte al buio si scelgono per singola telecamera, fra le impostazioni avanzate.

**In prova, senza notifiche.** Lo storico registra le allerte che darebbe un nuovo criterio basato sulla luminosità, per valutarlo su una telecamera vera prima di attivarlo.

**Chi aggiorna dalla 2.0.11** non vede la configurazione guidata, perché la telecamera è già impostata: si apre quando serve da Impostazioni. Se l'analisi a tasselli è ancora attiva compare un avviso, e basta togliere la spunta. La riga sotto *Mostra impostazioni avanzate* dice quali valori sono diversi da quelli consigliati.

Il programma non è firmato. Alla prima apertura Windows mostra "Windows ha protetto il PC": premere **Ulteriori informazioni** e poi **Esegui comunque**. Le istruzioni complete sono nel README.
