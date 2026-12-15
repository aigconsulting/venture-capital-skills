# Modello di scheda: scouting investitori

1. **Profilo**: azienda, settore, geografia, stadio, capitale richiesto (importo, valuta), obiettivi (`objectives`), strumento (`instrument`), data analisi; `null` se non forniti. Fonti con `kind` (anche `stampa`) e `url`.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con motivo.
3. **Investitori**: ID `INV-nn`, nome, tipo (`fondo_vc`, `business_angel`, `fondo_di_fondi`, `intermediario`, `altro`, `non_noto`), mandato (settori, geografie, stadi, ticket min/max e valuta, `direct_investment` true/false/null, `ticket_conflicts` con valori come scritti, fonte e data), fonti (URL o riferimento, tipo, data come scritta con `date_precision`, `date_note`, esaminata sì/no), criteri `sector`/`geography`/`stage`/`ticket` (`si`/`no`/`non_noto`) e sintesi derivata, portafoglio, canale di candidatura pubblico, stato (sigle del [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md)), lacune.
4. **Decisioni pendenti**: fonti da verificare, scelte dell'impresa.

Coerenza del fit: `ticket` ricalcolato da ticket e capitale richiesto (stessa valuta); `geography` `si` solo se la geografia è nel mandato o inclusa per dichiarazione della fonte (`geography_inclusions` con `area`, `includes`, `ref`; nessuna inclusione dedotta); `VERIFICATO` solo con URL della fonte e quattro criteri determinati, altrimenti `DA_CONFERMARE`; pagina senza URL: `url_missing` `true` e lacuna.

Settore con `context.refs.sector` (citazione «…»), mai dal nome della società; tipo con `type_ref` (citazione) oppure `non_noto`.

Regole di forma: campo non fornito `null`, mai segnaposto né 0; ogni investitore con almeno una fonte; mandato e `si` solo da fonte esaminata e datata; sintesi `compatibile` solo con quattro `si`; nessun punteggio, ranking, probabilità, disponibilità di capitale né contatti personali.
