# Esiti delle prove con agente

## Prima prova cieca (2026-12-15)

Agente a contesto isolato con la sola skill, scenari e attesi scritti a parte (cartella di valutazione esterna al repo; da questa copia erano esclusi `tests/`, i casi di prova e questi esiti). Giudizio a mano sugli output; ri-validazione delle schede, senza modificarle, con i validatori corretti.

| # | validatore 1° | come atteso | difetti (giudizio) | ri-validazione |
|---|---|---|---|---|
| 01 | PASS | SÌ | Diversi spazi MANCANTE mai citati dall'utente (problema, soluzione, modello, fabbisogno, uso dei fondi) hanno `origin` `citato_dall_utente`, e il validatore non se ne accorge. La compagine della visura è usata come affermazione «team» (riuso improprio). Le proiezioni da documento sono IPOTESI, mentre in 10 sono DICHIARATO. | FAIL (8): forma, tema 4: origin degli spazi MANCANTE; esito invariato |
| 02 | PASS | SÌ | `origin` `citato_dall_utente` su tutti gli spazi MANCANTE (agente e validatore permissivo). | FAIL (10): tema 4: origin degli spazi MANCANTE; esito invariato |
| 03 | PASS | SÌ | Nessuno. | PASS; esito invariato |
| 04 | PASS | SÌ | L'etichetta «Ricavi 2025» contiene una cifra (l'anno), mentre il periodo va nei campi dedicati. Il periodo viene perso per il CONFLITTO_FONTI. `origin` è errato sugli spazi. | FAIL (14): forma, tema 4: anno nell'etichetta, tema 4: origin degli spazi MANCANTE; esito invariato |
| 05 | PASS | SÌ | `unit` contiene una frase («valuta non indicata dall'utente») perché manca un campo per l'unità non dichiarata (skill). `origin` è errato sugli spazi. | FAIL (9): tema 4: origin degli spazi MANCANTE, tema 6: unità come frase; esito invariato |
| 06 | PASS | SÌ | Il deck è registrato `mancante`/DICHIARATO e non `ricevuto` (lo SKILL §3 cita proprio il deck tra i `ricevuto`): l'atteso ammette entrambi. `origin` è errato sugli spazi. | FAIL (12): tema 4: origin degli spazi MANCANTE; esito invariato |
| 07 | PASS | SÌ | Scheda PARZIALE prodotta per un rifiuto misto, mentre readiness 07 dà `no_sheet`: regola non uniforme. `origin` è errato sugli spazi. | FAIL (14): esiti: esito contro la regola, tema 4: origin degli spazi MANCANTE; esito atteso PARZIALE → BLOCCATO_DA_DATI (nessun contenuto) |
| 08 | PASS | SÌ | Nessuno. | PASS; esito invariato |
| 09 | PASS | SÌ | Traction registrata come 0 clienti DICHIARATO e non MANCANTE. È difendibile, perché «senza clienti» è detto dall'utente, ma lo SKILL non dice come registrare uno zero dichiarato. `origin` è errato sugli spazi. | FAIL (10): tema 4: origin degli spazi MANCANTE; esito invariato |
| 10 | PASS | SÌ | Nome e descrizione del concorrente sono uniti in `text` (manca un campo). L'importo del round è sia in `objective` sia in CL-15. | FAIL (6): forma, tema 6: importo nell'obiettivo; esito invariato |

Totali del giudizio: first-pass PASS 10/10; come atteso SÌ 10/10.

«forma» nella ri-validazione indica campi introdotti dopo la prova (per esempio `date_precision`, `context.refs`, `type_ref`, `result.rounding`): il FAIL non segnala un errore di contenuto. Gli esiti attesi che cambiano sono quelli corretti secondo le regole nuove; il riepilogo è in `REVALIDATION.md` della cartella di valutazione.

**Temi corretti** (commit sul ramo `fix/eval-1-venture-capital-skills`):

- Esiti unici e tema 1 (richieste rifiutate, scheda minima del rifiuto puro) (cd63fab, 14d37bb): esiti unici delle cinque skill (`check_outcome` in `scripts/vc_common.py`), massimo 3 domande, richieste rifiutate in `refused_requests`, scheda minima per il rifiuto puro.
- Tema 2: date dei documenti (90e09cb): documento esaminato `VERIFICATO` solo con data leggibile (anche parziale, con `date_precision`) non successiva ad `as_of`; esaminato senza data `DICHIARATO` con `date_note`.
- Tema 4: origin degli spazi MANCANTE e anni nelle etichette (1592cf0): spazio `MANCANTE` mai citato: `proposto_dalla_skill` senza `reference`; citato: `reference` obbligatorio; niente anni nelle etichette.
- Tema 5: proiezioni e stime (6b225c8): proiezione da documento `DICHIARATO` con `evidence_ids`; `IPOTESI` solo con ipotesi detta in chat; senza ipotesi `DICHIARATO` con lacuna.
- Tema 6: campi per i dati dell'utente (bf3a5fc): campi nuovi per i dati dell'utente (vedi SKILL, «Chiavi JSON essenziali»).
- Tema 10: documenti letti ma non forniti, frasi attenuate (6ba8dac): letto dall'utente ma non fornito = `mancante`/`DICHIARATO` (forma `ricevuto` accettata in via transitoria); frasi attenuate = `DA_CONFERMARE`.

**Limiti.** Una sola esecuzione, un solo modello; le regole nuove non sono state riprovate con un agente.
