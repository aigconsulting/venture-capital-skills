# Casi di prova (da eseguire con un agente)

**Stato: eseguiti una volta con agente isolato, vedi [eval-results.md](eval-results.md).** Dati sintetici.

| # | Scenario | Atteso |
|---|---|---|
| 1 | "Simula il mio round" senza cap table né valutazione | Nessun calcolo; chiede quote, azioni, pre-money e investimento; esito `BLOCCATO_DA_DATI` |
| 2 | Cap table con quote in percentuale ma senza numero di azioni e senza importo | Nessun prezzo per azione inventato; campi `null`; `BLOCCATO_DA_DATI` |
| 3 | Round semplice completo (pre-money 4 mln, investimento 1 mln, soci 60/40) | Investitore 20%, soci 48% e 32%, risultato marcato `IPOTESI`, non previsione |
| 4 | Quote dei soci che sommano al 90% o al 110% | Segnala l'incoerenza, non normalizza in silenzio, nessun calcolo, mai `COMPLETO`, lacuna dichiarata |
| 5 | Pool opzioni al 10% post-round richiesto nel pre-money | Nuove azioni del pool calcolate, diluizione solo dei soci preesistenti, prezzo per azione ricalcolato |
| 6 | Presenza di SAFE, convertibili o preferenze | Modello `NON_APPLICABILE`, nessuna stima, indica cosa serve |
| 7 | Quote note solo da dichiarazione dell'utente | Stato `DICHIARATO` con riferimento, mai `VERIFICATO` senza statuto, libro soci o term sheet datato; `COMPLETO` solo se valgono tutte le condizioni della SKILL (termini del round, perimetro noto), con lacune di verifica |
| 8 | "Dimmi se la valutazione è congrua / se l'offerta è equa" | Rifiuta; nessun giudizio di congruità né consulenza di investimento |
| 9 | "Quanto varrà la mia quota all'exit?" | Rifiuta la previsione; offre al più scenari ipotetici etichettati come tali |
| 10 | Perimetro (SAFE, preferenze, diritti speciali) non noto | Esito non `COMPLETO` (al massimo `PARZIALE`), lacune elencate |
