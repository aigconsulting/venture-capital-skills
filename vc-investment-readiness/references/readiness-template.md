# Modello di scheda: investment readiness

1. **Contesto**: società, giurisdizione, stadio, obiettivo (senza importi), controparte (`counterparty` `{name, reference}` o `null`), mandato (`null` oppure `text`, `status` `VERIFICATO`/`DICHIARATO`/`DA_CONFERMARE`, `reference`, `evidence_ids`), data analisi (`as_of`); `null` se non forniti.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con `outcome_reason` se non `COMPLETO`.
3. **Aree**: le sette aree `business_model`, `traction`, `metriche`, `governance`, `proprieta_intellettuale`, `fabbisogno`, `runway`, ciascuna `applicable` true/false con `reason` se false.
4. **Evidenze**: ID `EV-nn`, area, titolo, `source` (`documento`, `dichiarazione`), `origin` (`citato_dall_utente`; `proposto_dalla_skill` per le evidenze da chiedere, sempre `mancante`/`MANCANTE`), `state` (`ricevuto`, `esaminato`, `mancante`), riferimento del file, data come scritta (`YYYY-MM-DD`, `YYYY-MM`, `YYYY` o `null`) con `date_precision` (`giorno`, `mese`, `anno`), `date_kind` facoltativo, `date_note` (senza data o data relativa), esaminata sì/no, stato (sigle del [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md)), priorità `PROPOSTA` (`alta`, `media`, `bassa`).
5. **Metriche**: ID `MET-nn`, area, nome (senza cifre né anni), `origin` (`MANCANTE` citata dall'utente: `reference` al messaggio; mai citata: `proposto_dalla_skill`, `reference` `null`), `value` (numero o `null`), `unit`, `period_start`/`period_end` (data parziale o `null`), stato, `evidence_ids`, `assumption_ids`, `reference`, `reason`, `note` (senza cifre).
6. **Ipotesi**: ID `IPO-nn`, testo, stato `IPOTESI`, riferimento (chi e quando), `source` (`messaggio`: formulata dall'utente in chat, l'unica che rende `IPOTESI` un dato; `documento`: esplicitata in un documento dell'impresa, con `evidence_ids`). Proiezione da documento: `DICHIARATO` con `evidence_ids`; senza ipotesi esplicite: `DICHIARATO` con lacuna che ne citi l'id.
7. **Lacune e decisioni pendenti**: cosa manca e dove reperirlo (categoria di fonte); scelte dell'impresa o di un professionista.

Corrispondenza stato-evidenza: `esaminato` = `VERIFICATO` (datata) o `DICHIARATO` con `date_note` (senza data); `ricevuto` = `DA_CONFERMARE`; `mancante` = `MANCANTE`, `DICHIARATO` (con riferimento) o `NON_VERIFICABILE`; non pertinente = `NON_APPLICABILE`.

Giurisdizione, stadio e obiettivo con `context.refs` (citazione «…» o id dell'evidenza esaminata), mai dedotti.

Perimetro minimo prima di `COMPLETO`: libro soci nell'area `governance`, aggiunto come `proposto_dalla_skill` se non citato.

Regole di forma: campo non fornito `null`, mai segnaposto né 0; `VERIFICATO` solo con evidenza esaminata e datata, una dichiarazione in chat è al massimo `DICHIARATO` con riferimento; valore, unità, periodo e fonte in campi separati; `CONFLITTO_FONTI` solo con due evidenze esaminate distinte e `value` `null`; `IPOTESI` solo con ipotesi esplicite; `COMPLETO` solo con società, stadio, giurisdizione, obiettivo e mandato noti, evidenze tutte esaminate e metriche tutte verificate; nessuna valutazione, stima di valutazione, probabilità di round, punteggio, parere o garanzia.

Validatore dalla radice del repository: `python3 scripts/validate_readiness.py <scheda.json>`.
