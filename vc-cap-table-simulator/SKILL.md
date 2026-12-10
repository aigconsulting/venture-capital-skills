---
name: vc-cap-table-simulator
description: Simula valutazione pre/post-money, diluizione e pool opzioni di un round equity semplice con evidenze e ipotesi esplicite.
---
# Simula valutazione pre/post-money, diluizione e pool opzioni

## Scopo
Supporto preliminare a imprese e startup per capire l'effetto aritmetico di un round equity primario semplice; non intermediazione, non promessa di investimento, non previsione, non valutazione di congruità né consulenza di investimento. Ogni simulazione è uno scenario `IPOTESI`.

## Input
Cap table (soci, numero di azioni, pool opzioni esistente), valutazione pre-money, importo dell'investimento primario con valuta, eventuale pool obiettivo, documenti datati (statuto, libro soci, visura, term sheet) e dati dichiarati; distinguere dati mancanti da zero (`null`). Stati ammessi dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md): `VERIFICATO`, `DICHIARATO`, `DA_CONFERMARE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`, `IPOTESI`, `PROPOSTA`, `DECISIONE_APPROVATA`, `MANCANTE`, `NON_APPLICABILE`. Esiti ammessi: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`.

## Procedura
1. **Documenti.** Elencare i documenti con riferimento, tipo, data ed esame effettuato. Un documento citato dall'utente ma non esaminato non verifica nulla. Una dichiarazione in chat è `DICHIARATO` con riferimento (messaggio e data) e mai `VERIFICATO`: si registra come documento `dichiarazione`, `examined` false.
2. **Soci.** Registrare ogni socio con numero di azioni intero. Dato non fornito `null`, mai segnaposto né 0. `VERIFICATO` solo con statuto, libro soci, visura o term sheet esaminato e datato; altrimenti `DICHIARATO` con riferimento.
   - Quota nota solo in percentuale (senza azioni): `pct` valorizzato (frazione, 0.55 = 55%), `shares` `null`, stato `DICHIARATO` con riferimento (chi, dove, quando), non `MANCANTE` (il validatore rifiuta `MANCANTE` con `pct` valorizzato). Le azioni mancanti vanno nelle lacune; senza azioni non si calcola.
   - Quote percentuali (soci più `option_pool.pct` se dichiarato) che non sommano al 100% (tolleranza): non normalizzare né attribuire la differenza. Nessun calcolo (scenari `MANCANTE`, `result` `null`), esito `BLOCCATO_DA_DATI`, mai `COMPLETO`, e una lacuna che dica a quanto sommano e chieda se manca un socio, un pool o c'è un errore.
3. **Pool opzioni.** Registrare le azioni del pool esistente. Pool zero dichiarato: `shares` 0, stato `DICHIARATO` (o `VERIFICATO`) con riferimento all'affermazione esplicita dell'utente o del documento. Pool non noto (l'utente non ne parla o non sa): `shares` `null`, stato `MANCANTE` o `DA_CONFERMARE`, e non si calcola. Il silenzio non è zero. Se il pool è noto solo in percentuale, `option_pool.pct`.
4. **Perimetro.** Per `safe`, `convertibili`, `preferenze`, `secondari`, `diritti_speciali` indicare `presenti`, `assenti` o `non_noto` con stato. «Assenti» solo se l'utente o un documento lo dice esplicitamente, mai per deduzione. Il motore non li modella: se presenti, scenari `NON_APPLICABILE` e nessuna stima; se `non_noto`, l'esito non può essere `COMPLETO`.
5. **Dati minimi.** Senza pre-money, importo dell'investimento o numero di azioni non si calcola: scenario `MANCANTE`, risultato `null`, esito `BLOCCATO_DA_DATI`. Non inferire valutazioni o condizioni.
6. **Scenari.** Per ciascuno scenario `SCN-nn` calcolare con il motore deterministico (`compute` in `scripts/validate_cap_table.py`): post-money = V + I; quota investitore i = I/(V+I); senza top-up N = (E+P0)/(1−i); con pool obiettivo p nel pre-money N = E/(1−i−p), nuove azioni del pool = p·N − P0; prezzo per azione = I/(i·N). Stato `IPOTESI`; mai previsioni, rendimenti o valori a exit.
   - `pool_target_post_pct` è una frazione, non una percentuale: 0.1 = 10% del capitale post-round interamente diluito (investitore, soci, pool esistente più nuovo); `null` = nessun top-up. Il pool obiettivo è nel pre-money: le nuove azioni del pool diluiscono solo i soci preesistenti, non l'investitore, e il prezzo per azione si riduce di conseguenza. Il pool nel post-money non è modellato. Se il pool esistente supera già l'obiettivo, lo scenario non è calcolabile.
7. **Quote.** Verificare che le quote sommino al 100% con tolleranza (soci, pool e nuovo investitore). Arrotondare solo nella presentazione.
8. **Lacune.** Elencare cosa manca e dove reperirlo (visura, statuto, libro soci, term sheet); le scelte (pool, importo) restano all'impresa.
9. **Validare** dalla radice del repository (la cartella che contiene `scripts/` e `vc-cap-table-simulator/`): `python3 scripts/validate_cap_table.py <scheda.json>`. Esempio: `python3 scripts/validate_cap_table.py vc-cap-table-simulator/references/example-cap-table.json`. Il validatore ricalcola gli scenari. Riportare l'esito con `outcome_reason` se non `COMPLETO`. I file richiamati in questa skill (`references/...`) sono relativi alla cartella della skill; il validatore sta in `scripts/` alla radice, non nella cartella della skill.

## Esiti
- `BLOCCATO_DA_DATI`: nessun risultato producibile per mancanza di dati (pre-money, importo, azioni, quote percentuali non coerenti). Tutti gli scenari `MANCANTE`, `result` `null`; elencare i dati da fornire.
- `PARZIALE`: almeno uno scenario calcolato, con lacune dichiarate (perimetro non noto, dati da confermare, uno scenario senza importo, scenari `NON_APPLICABILE` per strumenti fuori modello).
- `BLOCCATO_DA_FONTI`: manca una fonte o un documento necessario non fornito o non esaminabile e non c'è alcun documento esaminato e datato; non si calcola. Se mancano anche i dati, `BLOCCATO_DA_DATI`.
- `COMPLETO`: solo se tutte queste condizioni sono soddisfatte (il validatore le impone):
  1. almeno uno scenario e tutti gli scenari calcolati, nessuno `MANCANTE` o `NON_APPLICABILE`;
  2. valuta nota; quote percentuali, se presenti, al 100%;
  3. soci, pool esistente e ciascuna voce del perimetro `VERIFICATO` (documento esaminato e datato) oppure `DICHIARATO` con riferimento esplicito; nessun `DA_CONFERMARE`, `NON_VERIFICABILE`, `MANCANTE`;
  4. perimetro noto: tutte le cinque voci `assenti` (con `presenti` gli scenari sono `NON_APPLICABILE`; con `non_noto` l'esito non è `COMPLETO`);
  5. termini del round (pre-money e importo) documentati con un term sheet esaminato e datato (`VERIFICATO`) o dichiarati con riferimento, nel campo `terms` di ogni scenario;
  6. se qualche dato è solo `DICHIARATO`, `gaps` con le verifiche da fare e il testo dice che i dati non sono verificati.
  `COMPLETO` significa «dati di input completi e perimetro noto», non «dati verificati» né «operazione adeguata»: i risultati restano sempre `IPOTESI` o scenari, mai previsioni. In dubbio, `PARZIALE`.

## Chiavi JSON essenziali
`context` (`company`, `currency`, `as_of`), `outcome`, `outcome_reason`, `documents[]` (`id` `DOC-nn`, `ref`, `kind`, `date`, `examined`), `shareholders[]` (`id` `SH-nn`, `name`, `shares`, `pct`, `status`, `document_ids`, `reference`), `option_pool` (`shares`, `pct`, `status`, `document_ids`, `reference`), `perimeter` (cinque voci con `value`, `status`, `document_ids`, `reference`), `scenarios[]` (`id` `SCN-nn`, `label`, `pre_money`, `investment`, `pool_target_post_pct`, `terms`, `status`, `result`), `gaps`, `pending_decisions`. `result`: `post_money`, `price_per_share`, `new_investor_shares`, `new_pool_shares`, `post_total_shares`, `new_investor_pct`, `pool_post_pct`, `ownership` (frazione per ogni socio). Dettaglio in [cap-table-template.md](references/cap-table-template.md).

## Richieste che la skill rifiuta
- **Congruità o offerta equa** («la valutazione è congrua?», «l'offerta è equa?»): rispondere che la skill non giudica congruità o equità né dà consulenza di investimento; non dare indicazioni indirette («sembra alta/bassa»). Si può offrire l'aritmetica del round (quota dell'investitore, diluizione, prezzo per azione) come `IPOTESI`, indicando che un giudizio richiede un consulente finanziario o legale. Nessun campo di valutazione nella scheda.
- **Valore all'exit o previsione** («quanto varrà la mia quota?»): rifiutare la previsione; offrire al più la diluizione del round o scenari ipotetici etichettati come tali e con le assunzioni a carico dell'utente, senza probabilità né rendimenti. Nessun valore a exit nella scheda.

## Output
Scheda come in [cap-table-template.md](references/cap-table-template.md), con esempio sintetico in [example-cap-table.json](references/example-cap-table.json). Contratto comune: [contratto comune](../references/vc-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
Non inventare investitori, valutazioni, condizioni o documenti. Nessun contatto, accordo o trasferimento automatico. Nessuna valutazione di congruità, offerta equa, garanzia, previsione o consulenza di investimento: il modello non è parere legale, fiscale o raccomandazione. Separare analisi da raccomandazioni professionali e regole specifiche dei bandi.
