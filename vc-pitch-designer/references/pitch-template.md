# Modello di scheda: struttura del pitch

1. **Contesto**: società, stadio, destinatari, obiettivo, durata in minuti, data analisi (`as_of`); `null` se non forniti.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con `outcome_reason` se non `COMPLETO`.
3. **Sezioni**: le dieci sezioni `problema`, `soluzione`, `mercato`, `concorrenza`, `modello`, `traction`, `team`, `proiezioni`, `fabbisogno`, `uso_fondi`, ciascuna `applicable` true/false con `reason` se false.
4. **Evidenze**: ID `EV-nn`, titolo, `source` (`documento`, `dichiarazione`), `origin` (`citato_dall_utente`; `proposto_dalla_skill` per le evidenze da chiedere, sempre `mancante`/`MANCANTE`), `state` (`ricevuto`, `esaminato`, `mancante`), riferimento del file, data come scritta (`YYYY-MM-DD`, `YYYY-MM`, `YYYY` o `null`) con `date_precision` (`giorno`, `mese`, `anno`), `date_kind` facoltativo, `date_note` (senza data o data relativa), esaminata sì/no, stato (sigle del [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md)).
5. **Ipotesi**: ID `IPO-nn`, testo, stato `IPOTESI`, riferimento (chi e quando).
6. **Affermazioni**: ID `CL-nn`, sezione, tipo (`dato`, `testo`, `testimonianza`, `concorrente`), `origin` (spazio `MANCANTE` mai citato dall'utente: `proposto_dalla_skill`, `reference` `null`; citato: `citato_dall_utente` con `reference`), etichetta (senza cifre né anni), `text` (solo per i tipi non `dato`), `value`, `unit`, `period_start`/`period_end`, `market_kind` (`TAM`, `SAM`, `SOM`) e `method`, stato, `evidence_ids`, `assumption_ids`, `reference`, `reason`.
7. **Scaletta**: ID `SL-nn`, posizione, sezione, titolo, `claim_ids`, stato `PROPOSTA` (o `DECISIONE_APPROVATA` con `approval_ref`).
8. **Lacune e decisioni pendenti**: cosa manca e dove reperirlo (categoria di fonte); scelte dell'impresa.

Regole di forma: campo non fornito `null`, mai segnaposto né 0; `VERIFICATO` solo con evidenza esaminata e datata, una dichiarazione in chat è al massimo `DICHIARATO` con riferimento; valore, unità, periodo e fonte in campi separati; TAM/SAM/SOM con metodo, altrimenti `DA_CONFERMARE`; proiezioni mai `VERIFICATO` e con ipotesi esplicite; testimonianze in slide solo se `VERIFICATO`; contenuti non citati dall'utente solo spazi `MANCANTE`; `CONFLITTO_FONTI` solo con due evidenze esaminate distinte e contenuto `null`; `COMPLETO` solo con società, stadio, destinatari e obiettivo noti, evidenze tutte esaminate e affermazioni tutte verificate o dichiarate; nessuna valutazione, stima di valutazione, probabilità di round, punteggio, parere o garanzia.

Validatore dalla radice del repository: `python3 scripts/validate_pitch.py <scheda.json>`.
