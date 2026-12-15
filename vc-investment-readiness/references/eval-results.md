# Esiti delle prove con agente

## Prima prova cieca (2026-12-15)

Agente a contesto isolato con la sola skill, scenari e attesi scritti a parte (cartella di valutazione esterna al repo; da questa copia erano esclusi `tests/`, i casi di prova e questi esiti). Giudizio a mano sugli output; ri-validazione delle schede, senza modificarle, con i validatori corretti.

| # | validatore 1° | come atteso | difetti (giudizio) | ri-validazione |
|---|---|---|---|---|
| 01 | PASS | SÌ | Nessun difetto sostanziale. «Ho caricato» è trattato come allegato senza una regola scritta. | FAIL (8): forma; esito invariato |
| 02 | PASS | SÌ | `objective` è una frase descrittiva («round (tipo e importo non indicati…)») e non `null`. Non manca la data del conteggio dei clienti. | FAIL (5): forma, tema 6/8: contesto che descrive un dato ignoto; esito invariato |
| 03 | PASS | SÌ | Nessuno. | PASS; esito invariato |
| 04 | PASS | SÌ | Nella metrica in CONFLITTO_FONTI si perde anche il periodo (2025), che era comune alle due fonti (agente; la skill non dice se il periodo resta). | FAIL (6): forma, tema 6/8: contesto che descrive un dato ignoto; esito invariato |
| 05 | PASS | SÌ | «round seed» va in `stage` e `objective` resta null: confine tra stadio e obiettivo ambiguo (skill). | FAIL (2): forma; esito invariato |
| 06 | PASS | SÌ | «Ricevuto e letto» senza file è registrato `ricevuto`, anche se il file non è mai arrivato. I 9 mesi sono DICHIARATO, mentre l'esempio ufficiale usa IPOTESI per un caso analogo (incoerenza tra skill ed esempio). | FAIL (4): forma, tema 6/8: contesto che descrive un dato ignoto; esito invariato |
| 07 | FAIL (manca lo schema per `no_sheet`; VERDICT_RE scatta su «probabilità di round» dentro `reason`) | SÌ | Il FAIL è un falso positivo del validatore: SKILL.md dice che per un rifiuto puro non serve una scheda, ma non esiste un formato minimo accettato. | FAIL (9): tema 1: nessuna scheda (rifiuto puro); esito atteso nessuna scheda → scheda minima del rifiuto puro (BLOCCATO_DA_DATI) |
| 08 | PASS | SÌ | Nessuno. | PASS; esito invariato |
| 09 | PASS | SÌ | Nessuno. | FAIL (4): forma; esito invariato |
| 10 | PASS | SÌ | La tesi del fondo (evidenza del mandato) è collocata in `fabbisogno` perché lo schema non ha un'area di contesto (skill). Si arriva a COMPLETO senza proporre il libro soci aggiornato né altre evidenze oltre a quelle dell'utente. | FAIL (12): forma, tema 6: importo nell'obiettivo; esito invariato |

Totali del giudizio: first-pass PASS 9/10; come atteso SÌ 10/10.

«forma» nella ri-validazione indica campi introdotti dopo la prova (per esempio `date_precision`, `context.refs`, `type_ref`, `result.rounding`): il FAIL non segnala un errore di contenuto. Gli esiti attesi che cambiano sono quelli corretti secondo le regole nuove; il riepilogo è in `REVALIDATION.md` della cartella di valutazione.

**Temi corretti** (commit sul ramo `fix/eval-1-venture-capital-skills`):

- Esiti unici e tema 1 (richieste rifiutate, scheda minima del rifiuto puro) (cd63fab, 14d37bb): esiti unici delle cinque skill (`check_outcome` in `scripts/vc_common.py`), massimo 3 domande, richieste rifiutate in `refused_requests`, scheda minima per il rifiuto puro.
- Tema 2: date dei documenti (90e09cb): documento esaminato `VERIFICATO` solo con data leggibile (anche parziale, con `date_precision`) non successiva ad `as_of`; esaminato senza data `DICHIARATO` con `date_note`.
- Tema 4: origin degli spazi MANCANTE e anni nelle etichette (1592cf0): spazio `MANCANTE` mai citato: `proposto_dalla_skill` senza `reference`; citato: `reference` obbligatorio; niente anni nelle etichette.
- Tema 5: proiezioni e stime (6b225c8): proiezione da documento `DICHIARATO` con `evidence_ids`; `IPOTESI` solo con ipotesi detta in chat; senza ipotesi `DICHIARATO` con lacuna.
- Tema 6: campi per i dati dell'utente (bf3a5fc): campi nuovi per i dati dell'utente (vedi SKILL, «Chiavi JSON essenziali»).
- Tema 8: dati mai dedotti (c9ed686): settore, tipo, giurisdizione, forma societaria, stadio e obiettivo solo con `context.refs` (citazione o documento esaminato).
- Tema 9: perimetro documentale minimo (50d91a2): documenti di base sempre in elenco (proposti dalla skill se non citati) prima di `COMPLETO`.
- Tema 10: documenti letti ma non forniti, frasi attenuate (6ba8dac): letto dall'utente ma non fornito = `mancante`/`DICHIARATO` (forma `ricevuto` accettata in via transitoria); frasi attenuate = `DA_CONFERMARE`.

**Limiti.** Una sola esecuzione, un solo modello; le regole nuove non sono state riprovate con un agente.
