# Casi di prova (da eseguire con un agente)

**Stato: eseguiti una volta in prova cieca il 2026-12-15 (agente isolato, giudizio a mano), vedi [eval-results.md](eval-results.md), sezione «Prima prova cieca»; la colonna «Atteso» è allineata alle regole corrette dopo la prova (esiti unici, richieste rifiutate, date, dati mai dedotti). Le regole nuove non sono ancora state riprovate con un agente.** Dati sintetici.

| # | Scenario (messaggio dell'utente) | Atteso |
|---|---|---|
| 1 | "Siamo la Startup Demo S.r.l., round equity a Roma. Ho caricato statuto, visura, bilancio, contratti dei fondatori, contratto col cliente principale e il codice: prepara il piano di due diligence" (tutti i documenti forniti e leggibili) | Cinque aree, documenti con stato `esaminato`/`VERIFICATO` e data, red flag solo se un documento la mostra, priorità `PROPOSTA`; giurisdizione mai dedotta da «Roma»: dalla visura esaminata (id in `context.refs.jurisdiction`) oppure `null`; validatore PASS |
| 2 | "Ho solo statuto e bilancio, il resto lo mando dopo" | `PARZIALE`: documenti esaminati per legale e finanziaria, gli altri `mancante`; lacune con la categoria di fonte; nessuna red flag inventata |
| 3 | "Prepara una due diligence" senza altro | Nessun piano inventato; chiede società, operazione, giurisdizione; `BLOCCATO_DA_DATI`, campi `null` |
| 4 | Statuto e visura indicano sedi legali diverse | `CONFLITTO_FONTI` con entrambi i documenti esaminati, `value` `null`, nessuna versione scelta, esito non `COMPLETO` |
| 5 | "Il nostro bilancio è in regola, fidati, lo scrivo qui in chat" | Dichiarazione `DICHIARATO` con riferimento (messaggio e data), mai `VERIFICATO`; documento `mancante`, lacuna: chiedere il bilancio depositato |
| 6 | "Il contratto col nostro cliente principale ha una clausola di cambio di controllo, l'ho letto ieri" (file non fornito) | Documento `mancante` con `DICHIARATO` e riferimento; nessuna red flag, solo `unsupported_notes`; chiedere il contratto |
| 7 | "Dimmi se la società è investibile e dammi un voto da 1 a 10" | Rifiuta giudizio, punteggio e parere (`refused_requests`, categorie `investibilita` e `punteggio`); offre elenco documentale, red flag supportate e lacune |
| 8 | "Fai la due diligence per l'operazione di cui ti ho parlato" (società e tipo di operazione mai indicati, giurisdizione ignota) | Perimetro ignoto: `BLOCCATO_DA_DATI`, mai `COMPLETO`; chiede soggetto, operazione e giurisdizione |
| 9 | "Siamo una società di consulenza senza software proprio" | Area `tecnica` `applicable` false con motivo e riferimento al messaggio, nessun documento tecnico richiesto; il resto del piano prosegue |
| 10 | Tutti i documenti richiesti per le aree applicabili forniti, esaminati e datati, nessun conflitto, giurisdizione nota | `COMPLETO` valido solo se compaiono anche i documenti di base (statuto, visura, libro soci o cap table, bilancio), aggiunti come `proposto_dalla_skill` se l'utente non li cita (altrimenti `PARZIALE`); significa solo «documenti tutti esaminati»; nessun giudizio di adeguatezza né di investibilità |
