# Modello di scheda: piano di due diligence

1. **Contesto**: società, giurisdizione, tipo di operazione (senza il nome del soggetto), controparte (`counterparty` `{name, reference}` o `null`), stadio, data analisi (`as_of`); `null` se non forniti.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con `outcome_reason` se non `COMPLETO`.
3. **Aree**: le cinque aree `legale`, `finanziaria`, `tecnica`, `commerciale`, `team`, ciascuna `applicable` true/false con `reason` se false.
4. **Documenti richiesti**: ID `DOC-nn`, area, titolo, `source` (`documento`, `dichiarazione`), `origin` (`citato_dall_utente`; `proposto_dalla_skill` per i documenti da chiedere, sempre `mancante`/`MANCANTE`), `state` (`ricevuto`, `esaminato`, `mancante`), riferimento del file, data come scritta (anche parziale) con `date_precision` (`giorno`, `mese`, `anno`), `date_kind` facoltativo (`chiusura_esercizio`, `approvazione`, `versione`, `estrazione`...), `date_note` (senza data o data relativa come «ieri»), esaminato sì/no, stato (sigle del [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md)), priorità `PROPOSTA` (`alta`, `media`, `bassa`).
5. **Red flag**: ID `RF-nn`, area, fatto documentato, documenti esaminati a sostegno, stato `VERIFICATO`, priorità `PROPOSTA`.
6. **Conflitti fra fonti**: ID `CF-nn`, tema, almeno due documenti esaminati distinti, `value` `null`, stato `CONFLITTO_FONTI`.
7. **Note non supportate**: ID `NOTA-nn`, segnalazioni dell'utente senza documento esaminato, stato `DICHIARATO`/`IPOTESI`/`DA_CONFERMARE`, riferimento (messaggio e data); cifre citate ma non verificate in `figures` (`what`, `amount`, `currency`, `period`, `source`; `null` se non dichiarati).
8. **Lacune e decisioni pendenti**: cosa manca e dove reperirlo (categoria di fonte); scelte dell'impresa o di un professionista.

Corrispondenza stato-documento: `esaminato` = `VERIFICATO` (documento esaminato e datato) o `DICHIARATO` con `date_note` (esaminato senza data); `ricevuto` = `DA_CONFERMARE`; `mancante` = `MANCANTE`, `DICHIARATO` (con riferimento) o `NON_VERIFICABILE`; non pertinente = `NON_APPLICABILE`.

Giurisdizione con `context.refs.jurisdiction` (citazione «…» o id del documento esaminato), mai dedotta da una città.

Perimetro minimo prima di `COMPLETO`: legale (statuto o atto costitutivo, visura, libro soci o cap table), finanziaria (bilancio), aggiunti come `proposto_dalla_skill` se non citati.

Regole di forma: campo non fornito `null`, mai segnaposto né 0; `VERIFICATO` solo con documento esaminato e datato, una dichiarazione in chat è al massimo `DICHIARATO` con riferimento; red flag solo con documento esaminato; `CONFLITTO_FONTI` solo con due documenti esaminati distinti e `value` `null`; priorità `PROPOSTA`; `COMPLETO` solo con società, operazione e giurisdizione note, tutti i documenti esaminati e nessun conflitto; nessun giudizio di investibilità, punteggio, parere o garanzia.

Validatore dalla radice del repository: `python3 scripts/validate_due_diligence.py <piano.json>`.
