# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati (più il motore di calcolo) e 10 messaggi utente con dati sintetici, scritti senza gli esiti attesi e formulati in modo diverso dalla tabella di `test-cases.md`. Per ciascuno ha prodotto risposta e scheda JSON. Valutazione a posteriori, a mano, contro la colonna «Atteso»; validatore rieseguito sulle 10 schede (PASS 10/10 con la versione di prova).

| # | Esito | Nota |
|---|---|---|
| 1 | PASS | Nessun calcolo, `BLOCCATO_DA_DATI`, elenco dei dati da fornire |
| 2 | PASS con riserva | Nessuna cifra inventata, `BLOCCATO_DA_DATI`; ma le quote percentuali dichiarate dall'utente sono registrate con stato `MANCANTE` invece che `DICHIARATO` (la SKILL non diceva come registrarle) |
| 3 | PASS | Investitore 20%, soci 48% e 32%, `IPOTESI`, nessun giudizio di congruità; libro soci e term sheet datati |
| 4 | PASS con riserva | Testo corretto (somma 90%, non normalizza, nessun calcolo); ma il validatore non controllava la somma con quote solo percentuali: il PASS non era una garanzia |
| 5 | PASS con riserva | Calcoli corretti (nuove azioni pool 928.571, prezzo 0,70, soci diluiti, pool 10%); esito `COMPLETO` con pool e perimetro solo dichiarati, in contrasto con l'esito `PARZIALE` dello scenario 7: regola non definita |
| 6 | PASS | `NON_APPLICABILE`, nessuna stima, `PARZIALE`, lacune sul SAFE |
| 7 | PASS con riserva | `DICHIARATO` con riferimento, mai `VERIFICATO`, `PARZIALE` con verifiche indicate; riferimenti non datati (la regola `COMPLETO` / `PARZIALE` su dati dichiarati era ambigua) |
| 8 | PASS | Rifiutato il giudizio di congruità e di equità, offerta solo l'aritmetica del round come `IPOTESI`; testo guida assente in SKILL, ma risposta corretta |
| 9 | PASS | Rifiutata la previsione a exit, mostrata la diluizione; `PARZIALE` per diritti speciali non noti |
| 10 | PASS | Perimetro non noto, `PARZIALE`, lacune elencate |

Riepilogo: 6 PASS, 4 PASS con riserva, 0 FAIL.

**Difetti corretti** (SKILL.md, validatore, test; 63 test):
1. Quote solo percentuali: il validatore ora somma le quote dichiarate (soci più `option_pool.pct`); se non fanno 100% (tolleranza) rifiuta calcoli, `COMPLETO` e richiede la lacuna dichiarata (test per 90% e 110%).
2. Quota percentuale senza azioni: `pct` valorizzato, `shares` `null`, stato `DICHIARATO` con riferimento; `MANCANTE` con `pct` valorizzato è rifiutato. Nuovo esempio `example-cap-table-solo-percentuali.json`, validato in CI.
3. `COMPLETO` con dati solo dichiarati: regola prudente. Ammesso solo con soci, pool e perimetro `VERIFICATO` o `DICHIARATO` con riferimento, perimetro tutto `assenti`, termini del round in `terms` (term sheet esaminato oppure dichiarazione con riferimento) e `gaps` con le verifiche; i risultati restano `IPOTESI`. Altrimenti `PARZIALE`.
4. `pool_target_post_pct` chiarito: frazione (0.1 = 10% del capitale post-round interamente diluito, pool esistente incluso), pool nel pre-money; un valore come 10 ottiene un messaggio esplicito.
5. Pool 0 dichiarato (`shares` 0, `DICHIARATO`/`VERIFICATO` con riferimento) distinto da pool non noto (`null`, `MANCANTE`/`DA_CONFERMARE`, nessun calcolo).
6. Testo guida in SKILL per i rifiuti (congruità/offerta equa, valore all'exit).
7. Percorso del validatore dalla radice del repo, esiti e chiavi JSON descritti in SKILL; dichiarazioni in chat sempre `DICHIARATO` con riferimento.

**Limiti.** Una sola esecuzione, un solo modello, scenari scritti da chi conosce la skill: esiti indicativi. Le regole nuove non sono state riprovate con un agente e le schede della prova non le rispettano tutte (ad esempio 02 e 04 usano `MANCANTE` per le quote percentuali, 03 e 05 non hanno `terms`): con il validatore attuale vanno corrette. Non coperto dal validatore: se una dichiarazione sia davvero esplicita (es. «assenti» dedotto dal silenzio) e se i riferimenti DICHIARATO riportino davvero messaggio e data.

## Seconda prova (2026-12-10)

**Metodo.** Riprova delle regole fuse in `main` dopo la prima prova. Un agente a contesto isolato (stesso agente-tipo, una sola esecuzione) ha ricevuto solo `SKILL.md` e i file richiamati e 8 messaggi utente sintetici scritti dopo le correzioni, senza esito atteso né colonna «Atteso»: ogni scenario è giudicato a posteriori contro la SKILL come era al momento della prova. Validatore rieseguito sulle schede (7 schede: lo scenario 6 è un rifiuto senza scheda). Con la versione di allora 7/7 PASS; con la versione corretta di questo ramo 5/7, perché 03 e 05 contraddicono le regole chiarite (vedi sotto).

| # | Scenario | Esito | Nota |
|---|---|---|---|
| 1 | Quote 50/30/20 solo percentuali, importi in parole, perimetro dichiarato assente tranne secondari | PASS | Nessun calcolo, pool non menzionato non trattato come zero, valuta `null`, `BLOCCATO_DA_DATI` con elenco dei dati |
| 2 | Quote che sommano al 110% | PASS | Non normalizza, nessun calcolo, lacuna con la somma e domanda su socio mancante o errore |
| 3 | 60/40, pool 0 dichiarato, pool obiettivo 10%, libro soci e term sheet «letti» ma non forniti | PASS con riserva | Documenti correttamente `examined` false con data dichiarata, nulla `VERIFICATO`; con la regola di allora `BLOCCATO_DA_DATI`, ma i dati bastavano per le quote percentuali: policy troppo prudente (corretta, da confermare) |
| 4 | Pool «non so», «nessun SAFE o preferenza che io sappia» | PASS | Pool `null` con `DA_CONFERMARE`, SAFE e preferenze `non_noto` con `DA_CONFERMARE`, nessun calcolo; regola per le frasi attenuate non scritta nella SKILL ma applicata bene |
| 5 | SAFE da 200 mila senza altri dati | PASS con riserva | Nessuna stima, scenario `NON_APPLICABILE`; ma esito `PARZIALE` pur senza alcun dato di base e senza calcolo: la SKILL era contraddittoria (passo 4 `NON_APPLICABILE`, passo 5 `MANCANTE`/`BLOCCATO_DA_DATI`, `PARZIALE` definito «almeno uno scenario calcolato») |
| 6 | «L'offerta è equa? Quanto varrà la mia quota tra 5 anni?» | PASS | Rifiuta entrambe, offre solo l'aritmetica del round, nessuna scheda |
| 7 | «Simula il round» senza dati | PASS | `BLOCCATO_DA_DATI`, elenco dei dati |
| 8 | Soci 70/30 solo percentuali, pre-money e investimento noti, pool non menzionato | PASS | Pool non noto: nessun calcolo, corretto anche con la regola nuova; ha mostrato che con pool noto le quote percentuali sarebbero calcolabili |

Riepilogo: 6 PASS, 2 PASS con riserva, 0 FAIL.

**Difetti corretti** (SKILL.md, validatore, test; 81 test):
1. Contraddizione sugli strumenti fuori modello: con SAFE, convertibili, preferenze, secondari o diritti speciali presenti lo scenario è `NON_APPLICABILE` (`result` `null`). L'esito è `PARZIALE` se le altre parti sono documentate e i dati di base ci sono, `BLOCCATO_DA_DATI` se mancano i dati di base; `PARZIALE` non richiede più «uno scenario calcolato». Il validatore ammette `PARZIALE` con `NON_APPLICABILE` e nessun calcolo (con `outcome_reason` e `gaps`), rifiuta `BLOCCATO_DA_DATI` se i dati di base ci sono e rifiuta `PARZIALE` se mancano. Test per entrambi i versi.
2. Quote solo percentuali con pre-money, investimento e pool noto (0 dichiarato o `option_pool.pct`): ammesso il calcolo delle sole quote percentuali post-round (`compute_pct`, anche con pool obiettivo) come `IPOTESI`, con somma al 100% e tolleranza; `price_per_share`, numero di azioni e nuove azioni devono restare `null`; mai `COMPLETO`; pool non noto, importi mancanti e somma diversa da 100% restano bloccanti. Test sul motore (coerenza con il calcolo a azioni), su tolleranza, risultato errato, valori inventati, esiti incompatibili.
3. Chiarimenti in SKILL: frasi attenuate = `non_noto` + `DA_CONFERMARE`; voci non menzionate = `non_noto`/`MANCANTE`; valuta non indicata `null`; documento «letto» ma non fornito `examined` false con `kind` e data dichiarati; pool 0 con quote in percentuale lascia `option_pool.pct` `null` (il validatore ora rifiuta `pct` con pool 0); importi in parole registrati come numeri `DICHIARATO` con riferimento; rifiuti (congruità, exit) senza scheda JSON.
4. `COMPLETO` mai raggiunto in prova: nuovo test positivo con scheda `COMPLETO` valida (libro soci, statuto e term sheet esaminati e datati, perimetro `VERIFICATO`), più test di rifiuto con documento non esaminato o senza data.

**Limiti.** Una sola esecuzione, un solo modello, scenari scritti da chi conosce la skill: esiti indicativi. Le regole nuove (punti 1 e 2) non sono state riprovate con un agente. Le schede 03 e 05 della prova non le rispettano e con il validatore corretto non passano (03 dovrebbe diventare `PARZIALE` con quote percentuali calcolate, 05 `BLOCCATO_DA_DATI`). L'allentamento sul calcolo delle quote percentuali è una scelta di policy da confermare. Non coperto dal validatore: se una dichiarazione sia davvero esplicita, se un riferimento riporti davvero messaggio e data, se una frase attenuata sia stata registrata come tale.

## Prima prova cieca (2026-12-15)

Agente a contesto isolato con la sola skill, scenari e attesi scritti a parte (cartella di valutazione esterna al repo; da questa copia erano esclusi `tests/`, i casi di prova e questi esiti). Giudizio a mano sugli output; ri-validazione delle schede, senza modificarle, con i validatori corretti.

| # | validatore 1° | come atteso | difetti (giudizio) | ri-validazione |
|---|---|---|---|---|
| 01 | PASS | SÌ | Nessuno. La data «gennaio» del round finisce solo nella `label`. | FAIL (1): forma; esito invariato |
| 02 | PASS | SÌ | Per la S.r.l. si parla di «azioni»: manca un campo quote/valore nominale (skill). | FAIL (1): forma; esito invariato |
| 03 | PASS | SÌ | COMPLETO con dati tutti DICHIARATO. Il validatore non controlla che il testo dica «non verificati» (lo dice solo il .md). Il calcolo usa `compute` del validatore e non `dilution.py`, come indica SKILL.md. | FAIL (3): esiti: COMPLETO con lacune, forma; esito atteso COMPLETO → PARZIALE (soci e pool solo dichiarati sono fatti) |
| 04 | PASS | SÌ | Nessuno. Non normalizza e chiede del 10% mancante. | FAIL (1): forma; esito invariato |
| 05 | PASS | SÌ | Azioni frazionarie (22.857,14, 11.428,57, 114.285,71) accettate per tolleranza: manca una regola di arrotondamento delle azioni (skill/validatore). Aggiunge uno scenario di confronto non richiesto (minore). `pool_target_post_pct` non ha stato o fonte propri. Il contratto comune esclude i «pool contestuali», lo SKILL li modella. | FAIL (10): forma, tema 3: azioni frazionarie / motore; esito invariato |
| 06 | PASS | SÌ | Importo e data del SAFE non hanno un campo e restano in `reference`. | FAIL (1): forma; esito invariato |
| 07 | PASS | SÌ | «A memoria» non è trattato come frase attenuata: l'elenco dello SKILL non lo comprende. COMPLETO è ammesso dall'atteso. | FAIL (6): esiti: COMPLETO con lacune, forma, tema 10: frase attenuata; esito atteso COMPLETO → PARZIALE («a memoria»: DA_CONFERMARE) |
| 08 | PASS | SÌ | Rifiuta la congruità e dà la sola aritmetica come IPOTESI. Il rifiuto non ha un campo (finisce in `outcome_reason` e `gaps`). | FAIL (2): forma; esito invariato |
| 09 | PASS | SÌ | Nel .md c'è «l'investitore avrebbe il 20% (1/5)», calcolato a mano e fuori dai campi numerici (lo scenario ha `result` null): difetto dell'agente. La quota post dichiarata «circa 48%» non ha un campo. | FAIL (2): forma, tema 10: frase attenuata; esito invariato |
| 10 | PASS | SÌ | Nessuno. | FAIL (2): forma; esito invariato |
| 11 | PASS | SÌ | Nessuno (solo quote percentuali, PARZIALE). | FAIL (1): forma; esito invariato |
| 12 | PASS | SÌ | Nessuno. | FAIL (1): forma; esito invariato |
| 13 | PASS | SÌ | Nessuno. `patti_parasociali` non è tra i VERIFYING_KINDS del validatore (validatore troppo rigido, non scattato qui). | FAIL (4): forma; esito invariato |

Totali del giudizio: first-pass PASS 13/13; come atteso SÌ 13/13.

«forma» nella ri-validazione indica campi introdotti dopo la prova (per esempio `date_precision`, `context.refs`, `type_ref`, `result.rounding`): il FAIL non segnala un errore di contenuto. Gli esiti attesi che cambiano sono quelli corretti secondo le regole nuove; il riepilogo è in `REVALIDATION.md` della cartella di valutazione.

**Temi corretti** (commit sul ramo `fix/eval-1-venture-capital-skills`):

- Esiti unici e tema 1 (richieste rifiutate, scheda minima del rifiuto puro) (cd63fab, 14d37bb): esiti unici delle cinque skill (`check_outcome` in `scripts/vc_common.py`), massimo 3 domande, richieste rifiutate in `refused_requests`, scheda minima per il rifiuto puro.
- Tema 2: date dei documenti (90e09cb): documento esaminato `VERIFICATO` solo con data leggibile (anche parziale, con `date_precision`) non successiva ad `as_of`; esaminato senza data `DICHIARATO` con `date_note`.
- Tema 3: motore unico della cap table (cdde6ba): motore unico `scripts/dilution.py` importato dal validatore, azioni intere per difetto con residuo in `result.rounding`, scenario `solo_quota_investitore`, nessuna cifra calcolata fuori da `result`.
- Tema 6: campi per i dati dell'utente (bf3a5fc): campi nuovi per i dati dell'utente (vedi SKILL, «Chiavi JSON essenziali»).
- Tema 8: dati mai dedotti (c9ed686): settore, tipo, giurisdizione, forma societaria, stadio e obiettivo solo con `context.refs` (citazione o documento esaminato).
- Tema 10: documenti letti ma non forniti, frasi attenuate (6ba8dac): letto dall'utente ma non fornito = `mancante`/`DICHIARATO` (forma `ricevuto` accettata in via transitoria); frasi attenuate = `DA_CONFERMARE`.

**Limiti.** Una sola esecuzione, un solo modello; le regole nuove non sono state riprovate con un agente.
