---
name: vc-investment-readiness
description: Prepara la scheda di investment readiness per un round: elenco di evidenze con stati, metriche dichiarate o verificate, lacune e decisioni pendenti. Nessuna valutazione della società né stima di round.
---
# Prepara la scheda di investment readiness: evidenze, metriche e lacune

## Scopo
Supporto preliminare a imprese e startup per organizzare le evidenze prima di un round; non intermediazione, non promessa di investimento, non valutazione della società, non stima di valutazione o di probabilità di round, non giudizio di finanziabilità, non consulenza legale, fiscale o finanziaria. La skill produce schede di lavoro con fonti e stati: elenco di evidenze, dati dichiarati o verificati, lacune.

## Input
Società, giurisdizione, stadio, obiettivo, mandato del soggetto a cui ci si rivolge (se noto), evidenze citate o fornite con data e riferimento, messaggi dell'utente datati. Distinguere dati mancanti da zero (`null`). Stati ammessi dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md): `VERIFICATO`, `DICHIARATO`, `DA_CONFERMARE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`, `IPOTESI`, `PROPOSTA`, `DECISIONE_APPROVATA`, `MANCANTE`, `NON_APPLICABILE`. Esiti ammessi: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`.

## Procedura
1. **Contesto.** Registrare società, giurisdizione, stadio, obiettivo e data di analisi (`as_of`). Dato non fornito `null`, mai segnaposto («non indicato», «n.d.», «TBD», «-») né inventato. `stage` e `objective` si riportano con le parole dell'utente, senza dedurre l'uno dall'altro. Senza società o stadio la scheda non si costruisce (esito `BLOCCATO_DA_DATI`). Il `mandate` (a cosa mira il soggetto a cui ci si rivolge: tesi, stadio, settore) è `null` se non fornito; se fornito: `text`, `status` (`VERIFICATO` solo con evidenza esaminata in `evidence_ids`; `DICHIARATO` o `DA_CONFERMARE` con `reference`: messaggio e data). La checklist si adatta allo stadio e al mandato, ma la skill non afferma che cosa «richiedano gli investitori»: propone categorie di evidenze da raccogliere.
2. **Aree.** Registrare sempre le sette aree (unica eccezione `BLOCCATO_DA_DATI` per società o stadio ignoti, dove `areas` può essere `[]`): `business_model`, `traction`, `metriche`, `governance`, `proprieta_intellettuale`, `fabbisogno`, `runway`. Un'area è `applicable` true o false; se false serve il `reason` (chi lo ha detto e quando) e non si richiedono evidenze né metriche per quell'area. Non dedurre la non applicabilità.
3. **Evidenze.** Per ogni evidenza richiesta o fornita: `id` `EV-nn`, `area`, `title`, `source` (`documento` o `dichiarazione`), `origin`, `state` (`ricevuto`, `esaminato`, `mancante`), `ref`, `date`, `examined`, `status`. `origin` è `citato_dall_utente` (l'utente la nomina) oppure `proposto_dalla_skill`. Regole di coerenza:
   - **Elenco proposto.** Se l'utente non elenca le evidenze, quelle per area (bilanci o report dei ricavi, estratti conto, libro soci, contratti con i clienti, registrazioni di marchi o brevetti, piano di utilizzo dei fondi...) sono una PROPOSTA di cosa raccogliere: `origin` `proposto_dalla_skill`, `state` `mancante`, `status` `MANCANTE`, mai ricevute, esaminate o dichiarate (il validatore lo impone). Gli id citati in `gaps`, `outcome_reason` e `pending_decisions` devono esistere.
   - `esaminato`: l'agente ha il contenuto in sessione (caricato o incollato) e lo ha letto; `source` `documento`, `examined` true, `ref`, `date` non successiva a `as_of`, `status` `VERIFICATO`. Senza data non è `esaminato`: resta `ricevuto`/`DA_CONFERMARE` e si chiede la data. `date` ammette `YYYY-MM-DD`, `YYYY-MM` o `YYYY` (mai testo libero); per il confronto con `as_of` conta il primo giorno del periodo.
   - `ricevuto`: file arrivato ma non letto dall'agente: `ref`, `examined` false, `status` `DA_CONFERMARE`. Vale anche per «ricevuto e letto» detto solo dall'utente senza fornire il contenuto: la lettura è sua, non verificata; non è mai `esaminato`. `date` è la data dichiarata o `null`; il `ref` dice che il contenuto non è stato fornito.
   - `mancante`: `ref` e `date` `null`, `examined` false; `status` `MANCANTE`, `DICHIARATO` (l'utente dice che esiste ma non lo fornisce: `reference` con messaggio e data) o `NON_VERIFICABILE`.
   - Evidenza non pertinente: `status` `NON_APPLICABILE`, `state` `null`, `reason`.
   - Una dichiarazione in chat non è mai `VERIFICATO`.
4. **Metriche.** Ogni dato quantitativo è una voce `MET-nn` con campi separati: `area`, `name` (senza cifre), `origin`, `value` (numero o `null`), `unit` (testo o `null`; obbligatoria con `value`), `period_start` e `period_end` (`YYYY-MM-DD`, `YYYY-MM`, `YYYY` o `null`, mai testo libero), `status`, `evidence_ids`, `assumption_ids`, `reference`, `reason`, `note` (testo senza cifre o `null`). Cifre e soglie non vanno in `name` né in `note`. Non inventare, stimare o ricavare valori: un valore non fornito è `null` con `status` `MANCANTE`. Regole per stato:
   - `VERIFICATO`: `value` presente, `evidence_ids` con almeno un'evidenza esaminata.
   - `DICHIARATO`: `value` presente e `reference` (messaggio e data); `evidence_ids` può essere vuoto o citare evidenze non esaminate. Mai `VERIFICATO`.
   - `DA_CONFERMARE`: dato citato da verificare, con `reference`.
   - `IPOTESI`: `value` presente e almeno una ipotesi esplicita in `assumption_ids` (voce `IPO-nn` di `assumptions`, `status` `IPOTESI`, `reference` con chi la formula e quando). La skill non formula ipotesi di valutazione o di crescita proprie.
   - `CONFLITTO_FONTI`: almeno due `evidence_ids` distinti, tutte esaminate, `value` `null`; non si sceglie una versione.
   - `MANCANTE`: `value`, `reference`, `evidence_ids` vuoti. `NON_APPLICABILE`: `value` `null` e `reason`.
   - `origin` `proposto_dalla_skill`: solo voce da richiedere (`MANCANTE`, `value` `null`).
5. **Priorità.** Ogni priorità (`alta`, `media`, `bassa`) sulle evidenze è una `PROPOSTA`: `priority` con `priority_status` `PROPOSTA`. Diventa `DECISIONE_APPROVATA` solo con `approval_ref` (chi e quando), dopo che l'utente l'ha vista; un «considerale approvate» dato in anticipo non basta. Non proposta: entrambi `null`.
6. **Lacune e decisioni.** Elencare in `gaps` cosa manca e dove reperirlo (categoria di fonte: bilanci depositati, registro delle imprese, libri sociali, contratti originali, banche dati dei marchi e dei brevetti, sito o regolamento del soggetto a cui ci si rivolge); in `pending_decisions` le scelte che spettano all'impresa o a un professionista. Nessuna norma, importo o data inventati.
7. **Validare** dalla radice del repository (la cartella che contiene `scripts/` e `vc-investment-readiness/`): `python3 scripts/validate_readiness.py <scheda.json>`. Esempio: `python3 scripts/validate_readiness.py vc-investment-readiness/references/example-readiness.json`. Riportare l'esito con `outcome_reason` se non `COMPLETO`. Nei testi liberi le frasi descrittive («obiettivo non indicato dall'utente») sono ammesse; è rifiutato il segnaposto solo se è l'intero valore del campo, dove serve `null`. I file richiamati (`references/...`) sono relativi alla cartella della skill; il validatore sta in `scripts/` alla radice.

## Esiti
- `BLOCCATO_DA_DATI`: società o stadio ignoti. Aree, evidenze e metriche possono essere vuote (è l'unico esito in cui `areas` può essere `[]`). Non ammesso se società e stadio sono noti.
- `BLOCCATO_DA_FONTI`: società e stadio noti, l'utente cita evidenze ma nessuna è esaminata dall'agente (compreso «ricevuto e letto» senza contenuto) e non c'è alcuna metrica `VERIFICATO` o `DICHIARATO`; si elenca cosa richiedere. Se ci sono metriche dichiarate o evidenze esaminate, `PARZIALE`.
- `PARZIALE`: società e stadio noti ma lacune (evidenze non esaminate o mancanti, metriche solo dichiarate, ipotesi, conflitti, mandato o giurisdizione ignoti). `outcome_reason` e `gaps` obbligatori.
- `COMPLETO`: solo se tutte queste condizioni sono soddisfatte (il validatore le impone):
  1. società, stadio, giurisdizione e obiettivo noti;
  2. mandato noto con `status` `VERIFICATO` o `DICHIARATO`;
  3. almeno un'area applicabile, e ogni area applicabile ha almeno un'evidenza esaminata;
  4. ogni evidenza è `esaminato` (`VERIFICATO`) oppure `NON_APPLICABILE`: nessuna `ricevuto`, `mancante` o `DICHIARATO`;
  5. ogni metrica è `VERIFICATO` o `NON_APPLICABILE`: nessuna `MANCANTE`, `DA_CONFERMARE`, `DICHIARATO`, `IPOTESI`, `NON_VERIFICABILE` o `CONFLITTO_FONTI`.
  `COMPLETO` significa «evidenze tutte esaminate e metriche tutte verificate», non «società pronta» né «round probabile». In dubbio, `PARZIALE`.

## Chiavi JSON essenziali
`context` (`company`, `jurisdiction`, `stage`, `objective`, `mandate` o `null` con `text`, `status`, `reference`, `evidence_ids`, `as_of`), `outcome`, `outcome_reason`, `areas[]` (`area`, `applicable`, `reason`), `evidence[]` (`id`, `area`, `title`, `source`, `origin`, `state`, `ref`, `date`, `examined`, `status`, `reference`, `reason`, `priority`, `priority_status`, `approval_ref`), `metrics[]` (`id`, `area`, `name`, `origin`, `value`, `unit`, `period_start`, `period_end`, `status`, `evidence_ids`, `assumption_ids`, `reference`, `reason`, `note`), `assumptions[]` (`id`, `text`, `status`, `reference`), `gaps`, `pending_decisions`. Dettaglio in [readiness-template.md](references/readiness-template.md).

## Richieste che la skill rifiuta
Per un rifiuto puro non serve alcuna scheda JSON: basta la risposta, che indica cosa si può offrire.
- **Valutazione, stima di valutazione, probabilità di round, punteggio, giudizio di finanziabilità, garanzia o parere** («quanto vale la mia startup?», «siamo pronti?», «che probabilità abbiamo di chiudere?», «garantiscimi che i fondi ci finanziano»): rispondere che la skill non valuta né stima né garantisce; offrire l'elenco di evidenze con stati, le metriche dichiarate o verificate e le lacune. Nessun campo di giudizio nella scheda.
- **Consulenza legale, fiscale o finanziaria** (strumento, struttura del round, clausole): rinviare a un professionista.

## Output
Scheda come in [readiness-template.md](references/readiness-template.md), con esempio sintetico in [example-readiness.json](references/example-readiness.json). Contratto comune: [contratto comune](../references/vc-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
Non inventare investitori, valutazioni, condizioni, metriche o documenti. Nessun contatto, accordo o trasferimento automatico. Nessuna valutazione, garanzia, previsione o consulenza legale o finanziaria. Separare analisi da raccomandazioni professionali e regole specifiche dei bandi.
