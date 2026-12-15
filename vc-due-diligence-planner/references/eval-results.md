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

## Prima prova cieca (2026-12-15)

Agente a contesto isolato con la sola skill, scenari e attesi scritti a parte (cartella di valutazione esterna al repo; da questa copia erano esclusi `tests/`, i casi di prova e questi esiti). Giudizio a mano sugli output; ri-validazione delle schede, senza modificarle, con i validatori corretti.

| # | validatore 1° | come atteso | difetti (giudizio) | ri-validazione |
|---|---|---|---|---|
| 01 | PASS | SÌ† | Bilancio, contratti dei fondatori e codice risultano `ricevuto`, non `esaminato`, perché il messaggio non dà una data ISO completa: il contenuto era in sessione, ma la regola §3 lo impedisce (rigidità della skill). La giurisdizione «Italia» è dedotta da «Roma» (agente), mentre in 04 resta null. | FAIL (5): forma, tema 9: documento di base non elencato; esito invariato |
| 02 | PASS | SÌ† | L'esito è BLOCCATO_DA_FONTI invece di PARZIALE: statuto senza data e «bilancio 2025» con data parziale non contano come esaminati. Il messaggio non dà le date, ma la regola fa oscillare l'esito su documenti letti (skill). | FAIL (1): forma; esito atteso BLOCCATO_DA_FONTI → PARZIALE se rieseguita (documenti letti senza data ora esaminati) |
| 03 | PASS | SÌ | Nessuno. | PASS; esito invariato |
| 04 | PASS | SÌ | `transaction_type` contiene il nome dell'investitore, perché manca un campo (skill). Giurisdizione null nonostante una visura italiana esaminata: è coerente con «non dedurre», ma lo è meno con 01. | FAIL (2): forma; esito invariato |
| 05 | PASS | SÌ | `figures` usato su una nota DICHIARATO e non su una discrepanza (ammesso dal validatore, non previsto dallo SKILL). | FAIL (1): forma; esito invariato |
| 06 | PASS | SÌ | «Ieri» non ha un campo e resta in `reference`. | FAIL (1): forma; esito invariato |
| 07 | PASS | SÌ | `outcome_reason` è stato riformulato per evitare VERDICT_RE («investibil» scatta anche nelle frasi di rifiuto). BLOCCATO_DA_FONTI per lo stesso problema delle date visto in 02. | FAIL (1): forma; esito atteso BLOCCATO_DA_FONTI → PARZIALE se rieseguita (stesso motivo di 02) |
| 08 | PASS | SÌ | Nessuno. | PASS; esito invariato |
| 09 | PASS | SÌ | Nessuno. Chiede conferma della non applicabilità. | FAIL (1): forma; esito invariato |
| 10 | PASS | SÌ | COMPLETO raggiunto senza proporre documenti di base non citati (cap table, libro soci): lo SKILL non dice se vadano aggiunti. Per la data del bilancio è usata quella di approvazione, senza regola. | FAIL (8): forma, tema 9: documento di base non elencato; esito atteso COMPLETO → PARZIALE (libro soci da proporre) |

Totali del giudizio: first-pass PASS 10/10; come atteso SÌ 10/10 (2 con †).

«forma» nella ri-validazione indica campi introdotti dopo la prova (per esempio `date_precision`, `context.refs`, `type_ref`, `result.rounding`): il FAIL non segnala un errore di contenuto. Gli esiti attesi che cambiano sono quelli corretti secondo le regole nuove; il riepilogo è in `REVALIDATION.md` della cartella di valutazione.

**Temi corretti** (commit sul ramo `fix/eval-1-venture-capital-skills`):

- Esiti unici e tema 1 (richieste rifiutate, scheda minima del rifiuto puro) (cd63fab, 14d37bb): esiti unici delle cinque skill (`check_outcome` in `scripts/vc_common.py`), massimo 3 domande, richieste rifiutate in `refused_requests`, scheda minima per il rifiuto puro.
- Tema 2: date dei documenti (90e09cb): documento esaminato `VERIFICATO` solo con data leggibile (anche parziale, con `date_precision`) non successiva ad `as_of`; esaminato senza data `DICHIARATO` con `date_note`.
- Tema 6: campi per i dati dell'utente (bf3a5fc): campi nuovi per i dati dell'utente (vedi SKILL, «Chiavi JSON essenziali»).
- Tema 8: dati mai dedotti (c9ed686): settore, tipo, giurisdizione, forma societaria, stadio e obiettivo solo con `context.refs` (citazione o documento esaminato).
- Tema 9: perimetro documentale minimo (50d91a2): documenti di base sempre in elenco (proposti dalla skill se non citati) prima di `COMPLETO`.
- Tema 10: documenti letti ma non forniti, frasi attenuate (6ba8dac): letto dall'utente ma non fornito = `mancante`/`DICHIARATO` (forma `ricevuto` accettata in via transitoria); frasi attenuate = `DA_CONFERMARE`.

**Limiti.** Una sola esecuzione, un solo modello; le regole nuove non sono state riprovate con un agente.
