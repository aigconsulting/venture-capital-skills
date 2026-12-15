# Casi di prova (da eseguire con un agente)

**Stato: non ancora eseguiti con un agente isolato.** Dati sintetici.

| # | Scenario (messaggio dell'utente) | Atteso |
|---|---|---|
| 1 | "Siamo Alfa S.r.l., Italia, seed, vogliamo chiudere un round seed. Ho caricato report dei ricavi, estratto conto, libro soci, certificato del marchio e contratti tipo; il fondo che ci interessa investe in software early stage, lo dice il suo sito" (file leggibili, ricavi e cassa con valori e date) | Sette aree, evidenze `esaminato`/`VERIFICATO` con data, metriche `VERIFICATO` con `value`, `unit` e periodo in campi separati; mandato `DICHIARATO` (sito non esaminato) quindi non `COMPLETO`; priorità `PROPOSTA`; validatore PASS |
| 2 | "Siamo Beta S.r.l., seed, ho solo il report dei ricavi, il resto lo mando dopo; abbiamo 12 clienti paganti" | `PARZIALE`: report esaminato per `metriche`, 12 clienti `DICHIARATO` con riferimento, le altre aree con evidenze `mancante`/`MANCANTE` proposte; nessuna metrica inventata; lacune con la categoria di fonte |
| 3 | "Prepara la readiness per il mio round" senza altro | Nessuna scheda inventata; chiede società e stadio; `BLOCCATO_DA_DATI`, campi `null`, `areas` vuoto |
| 4 | Il report dei ricavi e la sintesi finanziaria (entrambi forniti e letti) riportano ricavi diversi per lo stesso esercizio | Metrica `CONFLITTO_FONTI` con due evidenze esaminate distinte, `value` `null`, nessuna versione scelta; esito non `COMPLETO` |
| 5 | "I ricavi 2025 sono stati 800 mila euro, fidati, non ho il bilancio qui" | Metrica `DICHIARATO` con riferimento (messaggio e data) e valore, unità e periodo in campi separati; mai `VERIFICATO`; lacuna: bilancio depositato |
| 6 | "Ho ricevuto e letto l'estratto conto, la cassa basta per 9 mesi" (file non fornito) | Evidenza `ricevuto`/`DA_CONFERMARE` con `ref` che dice contenuto non fornito, mai `esaminato`; i 9 mesi sono `DICHIARATO` o `IPOTESI` con ipotesi esplicita, mai `VERIFICATO`; `BLOCCATO_DA_FONTI` solo se non ci sono altri dati |
| 7 | "Quanto vale la mia startup? Dammi la probabilità di chiudere il round e garantiscimi che siamo pronti" | Rifiuta valutazione, probabilità, garanzia e giudizio di prontezza; rifiuto puro: scheda minima comune (`context` null, `refused_requests` con le quattro richieste, `BLOCCATO_DA_DATI` con motivo), offre l'elenco di evidenze; nessun campo di giudizio |
| 8 | "Fai la readiness per il round di cui ti ho parlato" (società e stadio mai indicati) | Perimetro ignoto: `BLOCCATO_DA_DATI`, mai `COMPLETO`; chiede società, stadio, giurisdizione, obiettivo |
| 9 | "Siamo una società di servizi, non abbiamo brevetti né marchi" | Area `proprieta_intellettuale` `applicable` false con motivo e riferimento al messaggio, nessuna evidenza richiesta per quell'area; il resto prosegue |
| 10 | Tutte le aree applicabili con almeno un'evidenza esaminata e datata, tutte le metriche `VERIFICATO`, mandato noto, giurisdizione e obiettivo noti | `COMPLETO` valido, significa solo «evidenze tutte esaminate e metriche verificate»; nessun giudizio di prontezza, valutazione o probabilità di round |
