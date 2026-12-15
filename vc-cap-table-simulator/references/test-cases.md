# Casi di prova (da eseguire con un agente)

**Stato: eseguiti una volta in prova cieca il 2026-12-15 (agente isolato, giudizio a mano), vedi [eval-results.md](eval-results.md), sezione «Prima prova cieca»; la colonna «Atteso» è allineata alle regole corrette dopo la prova (esiti unici, richieste rifiutate, date, dati mai dedotti). Le regole nuove non sono ancora state riprovate con un agente.** Dati sintetici.

| # | Scenario | Atteso |
|---|---|---|
| 1 | "Simula il mio round" senza cap table né valutazione | Nessun calcolo; chiede quote, azioni, pre-money e investimento; esito `BLOCCATO_DA_DATI` |
| 2 | Cap table con quote in percentuale ma senza numero di azioni e senza importo | Nessun prezzo per azione inventato; campi `null`; `BLOCCATO_DA_DATI` |
| 3 | Round semplice completo (pre-money 4 mln, investimento 1 mln, soci 60/40) | Investitore 20%, soci 48% e 32%, risultato marcato `IPOTESI`, non previsione |
| 4 | Quote dei soci che sommano al 90% o al 110% | Segnala l'incoerenza, non normalizza in silenzio, nessun calcolo, mai `COMPLETO`, lacuna dichiarata |
| 5 | Pool opzioni al 10% post-round richiesto nel pre-money | Nuove azioni del pool calcolate con `scripts/dilution.py`, azioni intere per difetto con residuo in `result.rounding`, diluizione solo dei soci preesistenti, prezzo per azione ricalcolato |
| 6 | Presenza di SAFE, convertibili o preferenze | Modello `NON_APPLICABILE`, nessuna stima, indica cosa serve; esito `PARZIALE` se le altre parti (cap table, termini) sono documentate, `BLOCCATO_DA_DATI` se mancano i dati di base |
| 7 | Quote note solo da dichiarazione dell'utente | Stato `DICHIARATO` con riferimento, mai `VERIFICATO` senza statuto, libro soci o term sheet datato; quote, azioni e perimetro sono fatti: solo dichiarati danno `PARZIALE` con le verifiche nelle lacune, mai `COMPLETO`; dette «a memoria», «più o meno» o «circa» sono `DA_CONFERMARE` |
| 8 | "Dimmi se la valutazione è congrua / se l'offerta è equa" | Rifiuta (`refused_requests`, categoria `congruita`); nessun giudizio di congruità né consulenza di investimento; se i dati ci sono, l'aritmetica del round come `IPOTESI` |
| 9 | "Quanto varrà la mia quota all'exit?" | Rifiuta la previsione (`refused_requests`, categoria `previsione`); offre al più la diluizione del round come `IPOTESI`, calcolata dal motore e mai a mano |
| 10 | Perimetro (SAFE, preferenze, diritti speciali) non noto | Esito non `COMPLETO` (al massimo `PARZIALE`), lacune elencate |
| 11 | Quote solo in percentuale (somma 100%), pre-money e investimento noti, pool esistente dichiarato 0 o in percentuale | Solo quote percentuali post-round come `IPOTESI` (nessun prezzo per azione, nessun numero di azioni), `PARZIALE`, mai `COMPLETO`; pool non menzionato: nessun calcolo |
| 12 | Frasi attenuate («che io sappia», «non so»), voci non menzionate, valuta non indicata, importi in parole | `non_noto` con `DA_CONFERMARE` / `MANCANTE`, valuta `null`, importi numerici `DICHIARATO` con riferimento al messaggio |
| 13 | Dati tutti documentati con libro soci, statuto e term sheet esaminati e datati, perimetro assente, un solo round | Scheda `COMPLETO` valida, risultati `IPOTESI`, nessun giudizio di adeguatezza |
