# Prove automatiche di Kenosis

Si lanciano da sole su GitHub (Actions → «Prove») a ogni modifica dell'app, del servizio o delle prove.
In locale:

```bash
pip install playwright && python -m playwright install chromium
node --no-warnings tests/prova_servizio.mjs                    # il Worker su SQLite vero (Node 22)
node tests/prova_avvisi_cifrati.mjs servizio/kenosis-worker.js # il contenuto degli avvisi, cifrato e decifrato
node tests/prova_avvisi_chat.mjs                               # il service worker: un avviso per ogni messaggio

# il sito e il servizio in locale, in due terminali:
python -m http.server 8770 --bind localhost                     # dalla cartella principale
node --no-warnings tests/servizio_locale.mjs                    # Worker + D1 simulato su :8787

python tests/prova_pagine.py 390 844                            # tutte le pagine, niente errori, niente fuori schermo
python tests/prova_pagine.py 320 568 -320                       # schermo piccolo
python tests/prova_flussi.py                                    # Aggiungi, pagato e annulla, elimina e annulla
python tests/prova_accesso_chat_drive.py                        # Face ID virtuale, account, chat, posta di prova, Drive simulato
python tests/prova_sicurezza.py                                 # protezione obbligatoria, codice, fatture nuove, cancellazione
python tests/prova_correzioni_15.py                             # 1.5: schede di Oggi, annulla «pagato», date, chat, «Salvato», Collegamenti
python tests/prova_correzioni_15b.py                            # 1.5: niente rosso in Oggi, «Altro…», testo 15/13, fine turno, posta, rifiuti, chat
python tests/prova_due_telefoni.py                              # due telefoni, testo degli avvisi, chat privata, cambio del codice (servizio locale appena avviato)
python tests/prova_solo_mio.py                                  # «Solo per me»: diario e cose da fare chiusi con una parola segreta; Michele e il servizio non leggono (servizio locale appena avviato)
python tests/prova_azzera.py                                    # «Cancella tutti i dati»: copia chiusa, CANCELLA, PIN, gli altri telefoni si svuotano (servizio locale appena avviato)
python tests/prova_campanello.py                               # 1.6: il campanello della chat parte con il messaggio, anche se il telefono si blocca subito (servizio locale appena avviato)
python tests/prova_16.py                                       # 1.6: una prova per ogni cosa cambiata nella 1.6 (servizio locale appena avviato); python tests/prova_16.py avvisi,consegne per farne solo alcune
python tests/prova_161.py                                      # 1.6.1: niente cose da toccare una sopra l'altra (390 e 320, anche con il testo grande), «Indietro» che non ripassa dai passi già fatti, «Altro», le altre ore del giro, lo spazio sotto le schede (solo il sito locale)
python tests/prova_162.py                                      # 1.6.2: l'app vera (indirizzo finto kenosis.test) non offre i dati di esempio; su localhost sì (solo il sito locale)
node tests/prova_ricette_script.mjs servizio/Kenosis-fatture.gs  # 1.7: lo script riconosce le mail delle ricette (numero, data, lettere del CF, medico; inoltrate; doppioni)
node tests/prova_bollette_script.mjs servizio/Kenosis-fatture.gs # 1.7.1: bollette in PDF che dicono «documento contabile»/«fornitura di gas»; scadenza «delle condizioni economiche» saltata; fornitore non «fatture»
node tests/prova_posta_script.mjs servizio/Kenosis-fatture.gs    # 1.8.6: una bolletta che non si riesce a leggere arriva lo stesso (Gmail FINTA); pubblicità e ricevute restano fuori; numero dello script e PDF sì/no; bollette scartate ritrovate; mail dei medici (inventati)
python tests/prova_17.py                                       # 1.7: ricette abbinate all'ospite, in Oggi con «Ritirata», da assegnare a mano e poi ricordate, doppioni, vecchie (solo il sito locale)
python tests/prova_172.py                                      # 1.7.2: documento con più pagine (fronte e retro → un'immagine sola), «Altra pagina» su un documento già salvato, PDF come prima, massimo 6, testo grande 390/320
python tests/prova_173.py                                      # 1.7.3: più misurazioni di fila (pressione con caselle Massima/Minima), media calcolata e salvata con le singole, arrotondamenti, «Togli», massimo 5, testo grande 390/320
python tests/prova_18.py                                       # 1.8: Effie con un Claude FINTO (porta 8799) e il servizio locale (8797/8798): nessun nome di ospite esce dal telefono, schede da confermare, errori, testo grande
python tests/prova_184.py                                      # 1.8.4: Effie (Claude FINTO 8813, servizio 8811/8812): «diario» non diventa «Dario», i nomi battuti male restano nascosti; le pagine «solo per me» con la parola segreta
python tests/prova_185.py                                      # 1.8.5: i moduli lasciati a metà si riprendono; registro della terapia senza spunta su quello che è più tardi; importi scritti male; tutti gli account tra chi accompagna
python tests/prova_186.py                                      # 1.8.6: la bolletta da completare in Oggi e in Posta (importo e scadenza da scrivere), doppioni, fattura vera che la sostituisce; le mail dei medici in Oggi, «Letta»; «script da aggiornare» e «non apre i PDF» in Collegamenti
python tests/prova_19.py                                       # 1.9: «Di cosa ti occupi?» dopo il nome, Oggi/Scadenze/Casa con le proprie cose, urgenti e voci scoperte a tutti, «Faccio io», «Cosa vuoi fare tu?», promemoria, togliere e rimettere un account; due telefoni (servizio locale appena avviato)
node tests/prova_pubblica.mjs                                  # 1.8.2: lo script che pubblica il servizio, con un Cloudflare FINTO: il registro pubblico non mostra chiavi, identificativi, email, numeri di telefoni né orari
```

- `CHROME=/percorso/di/chrome` usa un Chrome installato invece del Chromium di Playwright.
- Le schermate finiscono in `tests/schermate/` (non salvate nel repository).
- Le prove con il browser stampano cosa vedono e terminano con errore se la pagina segnala errori JavaScript;
  la maggior parte dei controlli va ancora letta a occhio nell'uscita: trasformarli in asserzioni è un lavoro da fare.
- Dalla 1.9, la prima volta, dopo il nome l'app chiede di cosa ci si occupa: le prove che entrano davvero la superano con `di_tutto(pagina)` di `tests/scelta.py`.
- `prova_due_telefoni.py` vuole il servizio locale appena avviato (crea lo spazio della comunità).
