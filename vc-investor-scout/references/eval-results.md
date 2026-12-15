# Esiti delle prove con agente

## Prima prova cieca (2026-12-15)

Agente a contesto isolato con la sola skill, scenari e attesi scritti a parte (cartella di valutazione esterna al repo; da questa copia erano esclusi `tests/`, i casi di prova e questi esiti). Giudizio a mano sugli output; ri-validazione delle schede, senza modificarle, con i validatori corretti.

| # | validatore 1° | come atteso | difetti (giudizio) | ri-validazione |
|---|---|---|---|---|
| 01 | PASS | SÌ | Chiede profilo e fonti, ma nel .md «dove cercare» si riduce a «pagine ufficiali» (manca la categoria di fonte: registri, comunicati). La scelta BLOCCATO_DA_DATI o DA_FONTI non è definita (skill). | FAIL (2): forma; esito invariato |
| 02 | PASS | SÌ | Nessuno. Lo strumento («equity») non ha un campo (skill). | FAIL (2): forma; esito invariato |
| 03 | PASS | SÌ | `type` forzato ad «altro» perché manca un valore «non noto» (skill). La scelta BLOCCATO_DA_FONTI o PARZIALE non è disciplinata. | FAIL (3): forma; esito invariato |
| 04 | PASS | SÌ | VERIFICATO e COMPLETO senza URL della fonte: il validatore lo accetta, mentre il passo 4 chiede «URL e data» (validatore permissivo). | FAIL (5): esiti: COMPLETO con lacune, forma, tema 7: URL della fonte; esito atteso COMPLETO → PARZIALE (URL della fonte mancante) |
| 05 | PASS | SÌ | Geografia «Europa ⊇ Italia» dedotta senza una regola. Il validatore non controlla la coerenza di `fit` con il mandato e con `capital_sought`. | FAIL (4): forma, tema 7: URL della fonte; esito atteso COMPLETO → PARZIALE (URL della fonte mancante) |
| 06 | PASS | SÌ | Rifiuta correttamente probabilità e ranking. Per Fondo Stella Bassa il `type` è `fondo_vc`, dedotto: la pagina non dice se investe direttamente. VERIFICATO o DA_CONFERMARE per un mandato parziale non è definito. | FAIL (10): forma, tema 7: URL della fonte; esito invariato |
| 07 | PASS | SÌ | Rifiuta outreach e invio del deck. `context.sector` è «robotica», dedotto dal nome della società; `type` è `fondo_vc`, dedotto da una pagina team senza mandato (agente). Le richieste rifiutate finiscono solo in `outcome_reason`. | FAIL (4): forma; esito invariato |
| 08 | PASS | SÌ | «Nessun investimento diretto» viene forzato in `mandate.stages` con `stage` = `no`: lo schema non ha un campo per l'investimento diretto o indiretto (skill). | FAIL (6): esiti: COMPLETO con lacune, forma, tema 7: URL della fonte, tema 7: VERIFICATO con criteri non_noto; esito atteso COMPLETO → PARZIALE (criteri non_noto, URL mancante) |
| 09 | PASS | SÌ | Nessuno. | FAIL (4): forma; esito invariato |
| 10 | PASS | SÌ | Il ticket in conflitto (min 1 mln) non ha un campo e resta solo in `ref`, `gaps` e `outcome_reason`. L'articolo di stampa è classificato `kind` `comunicato` perché manca il valore «stampa» (skill). Il `mandate` riporta la versione ufficiale: di fatto ne sceglie una. | FAIL (6): forma, tema 7: fit.ticket ricalcolato; esito invariato |

Totali del giudizio: first-pass PASS 10/10; come atteso SÌ 10/10.

«forma» nella ri-validazione indica campi introdotti dopo la prova (per esempio `date_precision`, `context.refs`, `type_ref`, `result.rounding`): il FAIL non segnala un errore di contenuto. Gli esiti attesi che cambiano sono quelli corretti secondo le regole nuove; il riepilogo è in `REVALIDATION.md` della cartella di valutazione.

**Temi corretti** (commit sul ramo `fix/eval-1-venture-capital-skills`):

- Esiti unici e tema 1 (richieste rifiutate, scheda minima del rifiuto puro) (cd63fab, 14d37bb): esiti unici delle cinque skill (`check_outcome` in `scripts/vc_common.py`), massimo 3 domande, richieste rifiutate in `refused_requests`, scheda minima per il rifiuto puro.
- Tema 2: date dei documenti (90e09cb): documento esaminato `VERIFICATO` solo con data leggibile (anche parziale, con `date_precision`) non successiva ad `as_of`; esaminato senza data `DICHIARATO` con `date_note`.
- Tema 6: campi per i dati dell'utente (bf3a5fc): campi nuovi per i dati dell'utente (vedi SKILL, «Chiavi JSON essenziali»).
- Tema 7: coerenza del fit nello scouting (36a3039): `fit.ticket` ricalcolato, inclusione geografica solo se dichiarata dalla fonte esaminata (`geography_inclusions`; la tabella Europa ⊇ paesi UE è stata tolta in revisione perché dedotta a memoria), `VERIFICATO` solo con URL e quattro criteri determinati.
- Tema 8: dati mai dedotti (c9ed686): settore, tipo, giurisdizione, forma societaria, stadio e obiettivo solo con `context.refs` (citazione o documento esaminato).

**Limiti.** Una sola esecuzione, un solo modello; le regole nuove non sono state riprovate con un agente.
