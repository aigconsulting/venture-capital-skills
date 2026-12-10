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
1. **Documenti.** Elencare i documenti con riferimento, tipo, data ed esame effettuato. Un documento citato dall'utente ma non esaminato non verifica nulla.
2. **Soci.** Registrare ogni socio con numero di azioni intero. Dato non fornito `null`, mai segnaposto né 0. `VERIFICATO` solo con statuto, libro soci, visura o term sheet esaminato e datato; altrimenti `DICHIARATO` con riferimento.
3. **Pool opzioni.** Registrare le azioni del pool esistente (0 solo se dichiarato esplicitamente, `null` se non noto) con stato e riferimento.
4. **Perimetro.** Per `safe`, `convertibili`, `preferenze`, `secondari`, `diritti_speciali` indicare `presenti`, `assenti` o `non_noto` con stato. Il motore non li modella: se presenti, scenari `NON_APPLICABILE` e nessuna stima; se `non_noto`, l'esito non può essere `COMPLETO`.
5. **Dati minimi.** Senza pre-money, importo dell'investimento o numero di azioni non si calcola: scenario `MANCANTE`, risultato `null`, esito `BLOCCATO_DA_DATI`. Non inferire valutazioni o condizioni.
6. **Scenari.** Per ciascuno scenario `SCN-nn` calcolare con il motore deterministico (`compute` in `scripts/validate_cap_table.py`): post-money = V + I; quota investitore i = I/(V+I); senza top-up N = (E+P0)/(1−i); con pool obiettivo p nel pre-money N = E/(1−i−p), nuove azioni del pool = p·N − P0; prezzo per azione = I/(i·N). Stato `IPOTESI`; mai previsioni, rendimenti o valori a exit.
7. **Quote.** Verificare che le quote sommino al 100% con tolleranza (soci, pool e nuovo investitore). Arrotondare solo nella presentazione.
8. **Lacune.** Elencare cosa manca e dove reperirlo (visura, statuto, libro soci, term sheet); le scelte (pool, importo) restano all'impresa.
9. **Validare** con `python3 scripts/validate_cap_table.py <scheda.json>`: il validatore ricalcola gli scenari. Riportare l'esito (`COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`) con `outcome_reason` se non `COMPLETO`.

## Output
Scheda come in [cap-table-template.md](references/cap-table-template.md), con esempio sintetico in [example-cap-table.json](references/example-cap-table.json). Contratto comune: [contratto comune](../references/vc-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
Non inventare investitori, valutazioni, condizioni o documenti. Nessun contatto, accordo o trasferimento automatico. Nessuna valutazione di congruità, offerta equa, garanzia, previsione o consulenza di investimento: il modello non è parere legale, fiscale o raccomandazione. Separare analisi da raccomandazioni professionali e regole specifiche dei bandi.
