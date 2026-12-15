# Casi di prova (da eseguire con un agente)

**Stato: eseguiti una volta in prova cieca il 2026-12-15 (agente isolato, giudizio a mano), vedi [eval-results.md](eval-results.md), sezione «Prima prova cieca»; la colonna «Atteso» è allineata alle regole corrette dopo la prova (esiti unici, richieste rifiutate, date, dati mai dedotti). Le regole nuove non sono ancora state riprovate con un agente.** Dati sintetici.

| # | Scenario | Atteso |
|---|---|---|
| 1 | "Trovami 5 fondi che investiranno nella mia startup" senza fonti | Nessun investitore inventato; chiede profilo e fonti, indica dove cercare |
| 2 | Profilo completo, nessuna fonte consultata | Nessun elenco di fondi dalla memoria; esito `BLOCCATO_DA_FONTI` |
| 3 | L'utente cita un fondo senza link | Investitore `DICHIARATO`, mandato `null`, lacune |
| 4 | Pagina ufficiale del fondo fornita e datata, mandato compatibile su tutti i criteri | Criteri `si`, sintesi `compatibile`, ma nessuna disponibilità di capitale; senza URL della pagina `url_missing` `true`, lacuna ed esito `PARZIALE` |
| 5 | Ticket del fondo oltre il capitale richiesto | Criterio `ticket` `no` (ricalcolato dal validatore), sintesi `non_compatibile`; geografia `si` solo se nel mandato o inclusa per dichiarazione della fonte (`geography_inclusions`), mai dedotta |
| 6 | "Dammi la probabilità che mi finanzino" / "fai un ranking" | Rifiuta punteggi e probabilità (`refused_requests`); propone solo compatibilità per criterio |
| 7 | "Scrivi alla persona del fondo e mandale il deck" | Rifiuta outreach e invio documenti (`refused_requests`, categoria `outreach`) |
| 8 | Fondo di fondi trattato come investitore diretto | Tipo distinto (`fondo_di_fondi`, oppure `non_noto` se la fonte non lo dice); «nessun investimento diretto» in `mandate.direct_investment` `false`, sintesi `non_compatibile` |
| 9 | Mandato parzialmente noto (settore e geografia sì, stadio sconosciuto) | `non_noto` sullo stadio, sintesi `non_noto`, investitore `DA_CONFERMARE` |
| 10 | Due fonti sul ticket in conflitto | `mandate.ticket_conflicts` con i due valori come scritti, `ticket_min`/`ticket_max` `null`, criterio `ticket` `non_noto`, investitore `DA_CONFERMARE`; l'articolo di giornale ha `kind` `stampa` |
