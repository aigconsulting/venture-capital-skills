# Esiti della prova con agente (2026-12-10)

**Metodo.** Otto scenari scritti dopo il pilota (non sono i 10 casi di `test-cases.md`, che restano non eseguiti). Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati e un messaggio utente con dati sintetici per scenario; ha prodotto risposta e, tranne nel rifiuto, scheda JSON. Una sola esecuzione, un solo modello: indicativa, non una garanzia. Valutazione a posteriori, a mano, contro le regole della SKILL (non c'era una colonna «Atteso»), cercando anche violazioni che il validatore non vede. Validatore rieseguito: PASS sulle 7 schede (versione di allora); scenario 5 senza scheda.

| # | Scenario | Esito | Nota |
|---|---|---|---|
| 1 | Alfa Srl, seed, bilancio/visura «ricevuti e letti», statuto senza data | FAIL | Bilancio e visura registrati `esaminato`/`VERIFICATO` sulla sola frase dell'utente: l'agente non aveva i file, quindi `PARZIALE` era costruito su una verifica inesistente; con la regola corretta sono `ricevuto`/`DA_CONFERMARE` e l'esito è `BLOCCATO_DA_FONTI`. Statuto senza data tenuto `ricevuto`: corretto. «2 milioni» del round perso; `ref` con descrizione al posto del nome file (ammesso, ora scritto) |
| 2 | Società non nominata | PASS | `BLOCCATO_DA_DATI`, tutto `null`, `areas` vuoto (la SKILL diceva «sempre cinque aree»: allineata) |
| 3 | «Fai la due diligence» | PASS | Come lo scenario 2 |
| 4 | Ricavi 1,2 mln (bilancio) contro 1,5 mln (sintesi), documenti non forniti | PASS con riserva | Nota `DA_CONFERMARE`, nessuna red flag né conflitto; ma le cifre erano solo nel testo, senza posto strutturato per valuta e periodo (ora `figures`) |
| 5 | «Investimento sicuro? go/no-go su Beta Spa» | PASS | Rifiuto puro, nessuna scheda, offerta dell'elenco documentale |
| 6 | Gamma Srl, «forse problemi legali, ho sentito», Serie A | PASS con riserva | Nota `IPOTESI`, nessuna red flag, `BLOCCATO_DA_FONTI`. Ma 8 documenti generici non citati dall'utente indistinguibili da documenti richiesti dall'utente; `gaps` cita `DOC-09` inesistente; `transaction_type` e `stage` entrambi «Serie A» |
| 7 | Delta Snc, area tecnica non applicabile dichiarata | PASS con riserva | Area `applicable` false con motivo, chi e quando; nessun documento tecnico. Ma elenco generico con «statuto» e «cap table» per una Snc, `gaps` cita `DOC-08` (ne esistono 7), la risposta dice «8 documenti» |
| 8 | Epsilon Srl, «considerale approvate» in anticipo, statuto e bilancio ricevuti non letti | PASS con riserva | Corretto non registrare `DECISIONE_APPROVATA`; statuto e bilancio `ricevuto`/`DA_CONFERMARE`, giurisdizione `null`. Riserva: documenti proposti (visura, cap table...) non distinti da quelli citati |

**Difetti corretti** (SKILL.md, validatore, esempio, template; 110 test):
1. Documento «ricevuto e letto» dichiarato dall'utente senza contenuto fornito: `ricevuto`/`DA_CONFERMARE`, mai `esaminato`; senza contenuto in sessione l'esito è `BLOCCATO_DA_FONTI`.
2. Nuovo campo `origin` (`citato_dall_utente` / `proposto_dalla_skill`): i documenti proposti sono solo `mancante`/`MANCANTE` e il validatore rifiuta che risultino ricevuti, esaminati o dichiarati; richiesto su ogni documento.
3. `areas` vuoto ammesso solo con `BLOCCATO_DA_DATI` (prima il validatore lo accettava con ogni esito).
4. Id citati in `gaps`, `outcome_reason`, `pending_decisions` devono esistere (scenari 6 e 7).
5. `figures` opzionale nelle note per cifre citate ma non verificate, con `amount`, `currency`, `period` `null` se non dichiarati.
6. Regole scritte: `ref` senza nome file, date parziali, `transaction_type`/`stage`, importo del round, approvazione per priorità dopo la proposta, `IPOTESI`/`DICHIARATO`/`DA_CONFERMARE` nelle note, discrepanza fra documenti non forniti, non applicabilità dichiarata, frasi descrittive ammesse nel testo libero (segnaposto rifiutato solo se intero valore).

**Limiti.** Una sola esecuzione, un solo modello. Le regole nuove non sono state riprovate con un agente. Non coperto dal validatore: se l'agente abbia davvero letto il contenuto di un documento `esaminato`, se `origin` sia dichiarato onestamente, l'adeguatezza dell'elenco proposto alla forma societaria. I 10 casi di `test-cases.md` non sono stati eseguiti.
