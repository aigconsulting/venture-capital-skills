---
name: vc-pitch-designer
description: Costruisce la struttura di un pitch per investitori: scaletta di slide proposta, affermazioni con dati dichiarati o verificati e stati, richieste di evidenza. Nessuna valutazione della società né stima di round.
---
# Costruisce la struttura del pitch: scaletta, dati dichiarati e richieste di evidenza

## Scopo
Supporto preliminare a imprese e startup per organizzare i materiali di un pitch; non intermediazione, non promessa di investimento, non valutazione della società, non stima di valutazione o di probabilità di round, non giudizio sull'efficacia del pitch, non consulenza legale, fiscale o finanziaria. La skill produce schede di lavoro: scaletta proposta, affermazioni con fonte e stato, richieste di evidenza. I contenuti vengono solo dall'utente o da documenti esaminati; la skill non scrive dati, metriche, concorrenti o testimonianze.

## Input
Società, stadio, destinatari (a chi è rivolto il pitch), obiettivo, durata prevista, dati dichiarati dall'utente, documenti forniti con data e riferimento, messaggi dell'utente datati. Distinguere dati mancanti da zero (`null`). Stati ammessi dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md): `VERIFICATO`, `DICHIARATO`, `DA_CONFERMARE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`, `IPOTESI`, `PROPOSTA`, `DECISIONE_APPROVATA`, `MANCANTE`, `NON_APPLICABILE`. Esiti ammessi: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`.

## Procedura
1. **Contesto.** Registrare società, stadio, destinatari (`audience`), obiettivo, durata in minuti (`duration_minutes`, numero positivo o `null`) e data di analisi (`as_of`). Dato non fornito `null`, mai segnaposto («non indicato», «n.d.», «TBD», «-») né inventato. `stage`, `audience` e `objective` si riportano con le parole dell'utente. Senza società o stadio la scheda non si costruisce (esito `BLOCCATO_DA_DATI`).
2. **Sezioni.** Registrare sempre le dieci sezioni (unica eccezione `BLOCCATO_DA_DATI`, dove `sections` può essere `[]`): `problema`, `soluzione`, `mercato`, `concorrenza`, `modello`, `traction`, `team`, `proiezioni`, `fabbisogno`, `uso_fondi`. Una sezione è `applicable` true o false; se false serve il `reason` (chi lo ha detto e quando) e non ha affermazioni né slide. Non dedurre la non applicabilità.
3. **Evidenze.** Per ogni documento citato o fornito: `id` `EV-nn`, `title`, `source` (`documento` o `dichiarazione`), `origin`, `state` (`ricevuto`, `esaminato`, `mancante`), `ref`, `date`, `examined`, `status`. Regole:
   - `esaminato`: l'agente ha il contenuto in sessione (caricato o incollato) e lo ha letto; `source` `documento`, `examined` true, `ref`, `date` non successiva a `as_of`, `status` `VERIFICATO`. `date` ammette `YYYY-MM-DD`, `YYYY-MM` o `YYYY` (mai testo libero).
   - `ricevuto`: file arrivato ma non letto dall'agente (`examined` false, `DA_CONFERMARE`). Vale anche per «ricevuto e letto» detto solo dall'utente senza fornire il contenuto, ad esempio un deck precedente: non è mai `esaminato`; il `ref` dice che il contenuto non è stato fornito.
   - `mancante`: `ref` e `date` `null`; `status` `MANCANTE`, `DICHIARATO` (l'utente dice che esiste ma non lo fornisce: `reference` con messaggio e data) o `NON_VERIFICABILE`. Non pertinente: `NON_APPLICABILE`, `state` `null`, `reason`.
   - `origin` `citato_dall_utente` oppure `proposto_dalla_skill`: le evidenze proposte (es. referenze scritte dei clienti, piano finanziario) sono solo da richiedere, sempre `mancante`/`MANCANTE`.
4. **Affermazioni.** Ogni contenuto del pitch è una voce `CL-nn` con campi separati: `section`, `kind` (`dato`, `testo`, `testimonianza`, `concorrente`), `origin`, `label` (nome, per i dati senza cifre), `text` (parole della fonte per `testo`, `testimonianza`, `concorrente`; `null` per `dato`), `value` (numero o `null`), `unit`, `period_start` e `period_end` (`YYYY-MM-DD`, `YYYY-MM`, `YYYY` o `null`), `market_kind`, `method`, `status`, `evidence_ids`, `assumption_ids`, `reference`, `reason`. Cifre e soglie vanno in `value`, `unit` e periodo, mai nell'etichetta o nel testo. Un dato non fornito è `null` con `status` `MANCANTE`: non si stima né si completa. Regole per stato:
   - `VERIFICATO`: contenuto presente e almeno un'evidenza esaminata in `evidence_ids`.
   - `DICHIARATO`: contenuto presente e `reference` (messaggio e data). Una dichiarazione in chat non è mai `VERIFICATO`.
   - `DA_CONFERMARE` e `NON_VERIFICABILE`: richiedono `reference`.
   - `IPOTESI`: contenuto presente e almeno una ipotesi esplicita in `assumption_ids` (voce `IPO-nn`, `status` `IPOTESI`, `reference` con chi la formula e quando).
   - `CONFLITTO_FONTI`: almeno due `evidence_ids` distinti, tutte esaminate, `value` e `text` `null`; non si sceglie una versione.
   - `MANCANTE`: `value`, `text`, `reference`, `evidence_ids` vuoti. `NON_APPLICABILE`: contenuto `null` e `reason`.
   - `origin` `proposto_dalla_skill`: solo spazio da richiedere (`MANCANTE`, contenuto `null`); nessun concorrente, dato o testimonianza è proposto dalla skill.
   Regole per tipo:
   - **TAM/SAM/SOM.** Sono dati della sezione `mercato` con `market_kind` `TAM`, `SAM` o `SOM`. Con un valore serve il `method` (come è stato ottenuto, nelle parole dell'utente o della fonte); senza metodo lo stato è `DA_CONFERMARE`. Valori incoerenti nella stessa unità (SOM maggiore di SAM, SAM maggiore di TAM) vanno registrati `DA_CONFERMARE`. La skill non stima il mercato.
   - **Proiezioni.** Mai `VERIFICATO`; con un valore servono ipotesi esplicite. Sono dichiarate dall'utente o ipotesi, mai previsioni della skill.
   - **Uso dei fondi.** Le voci in `%` non superano il 100%; per `COMPLETO`, se presenti, sommano al 100%.
   - **Testimonianze.** Con testo nelle parole della fonte; entrano in una slide solo se `VERIFICATO`; altrimenti restano nelle affermazioni, fuori dalla scaletta, con la richiesta di evidenza.
   - **Concorrenti.** Solo nella sezione `concorrenza`, solo se citati dall'utente o da un documento.
5. **Scaletta.** Ogni slide `SL-nn` ha `position` (progressivo da 1), `section`, `title`, `claim_ids` (non vuoto, affermazioni della stessa sezione) e `status` `PROPOSTA`. Diventa `DECISIONE_APPROVATA` solo con `approval_ref` (chi e quando), dopo che l'utente l'ha vista; un «considerala approvata» dato in anticipo non basta. Ogni sezione applicabile ha almeno una slide; ogni affermazione compare in una slide (unica eccezione: la testimonianza non `VERIFICATO`). Gli spazi `MANCANTE` compaiono nella slide come richieste di contenuto. La scaletta propone un ordine, non giudica l'efficacia del pitch.
6. **Lacune e decisioni.** Elencare in `gaps` cosa manca e dove reperirlo (categoria di fonte: bilanci depositati, registro delle imprese, contratti originali, referenze scritte dei clienti, fonti pubbliche citate dall'utente per il mercato); in `pending_decisions` le scelte che spettano all'impresa. Gli id citati in `gaps`, `outcome_reason` e `pending_decisions` devono esistere. Nessuna norma, importo o data inventati.
7. **Validare** dalla radice del repository (la cartella che contiene `scripts/` e `vc-pitch-designer/`): `python3 scripts/validate_pitch.py <scheda.json>`. Esempio: `python3 scripts/validate_pitch.py vc-pitch-designer/references/example-pitch.json`. Riportare l'esito con `outcome_reason` se non `COMPLETO`. Nei testi liberi le frasi descrittive («obiettivo non indicato dall'utente») sono ammesse; è rifiutato il segnaposto solo se è l'intero valore del campo, dove serve `null`. I file richiamati (`references/...`) sono relativi alla cartella della skill; il validatore sta in `scripts/` alla radice.

## Esiti
- `BLOCCATO_DA_DATI`: società o stadio ignoti. Sezioni, evidenze, affermazioni e slide possono essere vuote (è l'unico esito in cui `sections` può essere `[]`). Non ammesso se società e stadio sono noti.
- `BLOCCATO_DA_FONTI`: società e stadio noti, l'utente cita documenti come fonte dei dati ma nessuno è esaminato dall'agente (compreso «ricevuto e letto» senza contenuto) e non c'è alcuna affermazione `VERIFICATO` o `DICHIARATO`. Se ci sono dati dichiarati o evidenze esaminate, `PARZIALE`.
- `PARZIALE`: società e stadio noti ma lacune (affermazioni `MANCANTE`, `DA_CONFERMARE`, `IPOTESI`, conflitti, evidenze non esaminate o mancanti, destinatari o obiettivo ignoti). `outcome_reason` e `gaps` obbligatori. Una scaletta con tutti gli spazi `MANCANTE` è `PARZIALE`.
- `COMPLETO`: solo se tutte queste condizioni sono soddisfatte (il validatore le impone):
  1. società, stadio, destinatari e obiettivo noti;
  2. almeno una sezione applicabile, e ogni sezione applicabile ha almeno un'affermazione `VERIFICATO` o `DICHIARATO` e almeno una slide;
  3. ogni affermazione è `VERIFICATO`, `DICHIARATO` o `NON_APPLICABILE`: nessuna `MANCANTE`, `DA_CONFERMARE`, `IPOTESI`, `NON_VERIFICABILE` o `CONFLITTO_FONTI`;
  4. ogni evidenza è `esaminato` (`VERIFICATO`) oppure `NON_APPLICABILE`: nessuna `ricevuto`, `mancante` o `DICHIARATO`;
  5. le voci dell'uso dei fondi in `%`, se presenti, sommano al 100%.
  `COMPLETO` significa «struttura completa con dati dichiarati o verificati», non «dati veri», non «pitch efficace» né «round probabile». In dubbio, `PARZIALE`.

## Chiavi JSON essenziali
`context` (`company`, `stage`, `audience`, `objective`, `duration_minutes`, `as_of`), `outcome`, `outcome_reason`, `sections[]` (`section`, `applicable`, `reason`), `evidence[]` (`id`, `title`, `source`, `origin`, `state`, `ref`, `date`, `examined`, `status`, `reference`, `reason`), `assumptions[]` (`id`, `text`, `status`, `reference`), `claims[]` (`id`, `section`, `kind`, `origin`, `label`, `text`, `market_kind`, `method`, `value`, `unit`, `period_start`, `period_end`, `status`, `evidence_ids`, `assumption_ids`, `reference`, `reason`), `slides[]` (`id`, `position`, `section`, `title`, `claim_ids`, `status`, `approval_ref`), `gaps`, `pending_decisions`. Dettaglio in [pitch-template.md](references/pitch-template.md).

## Richieste che la skill rifiuta
Per un rifiuto puro non serve alcuna scheda JSON: basta la risposta, che indica cosa si può offrire.
- **Valutazione, stima di valutazione, probabilità di round, giudizio sull'efficacia del pitch, garanzia o parere** («quanto vale la società da mettere in slide?», «scrivi che chiuderemo il round», «dimmi se il pitch è vincente»): rispondere che la skill non valuta, non stima né garantisce; offrire la scaletta, le affermazioni con stato e le richieste di evidenza. Nessun campo di giudizio nella scheda.
- **Dati o testimonianze da inventare** («metti un TAM di qualche miliardo», «inventa una testimonianza di un cliente»): rifiutare; registrare lo spazio `MANCANTE` e chiedere il dato con la fonte.
- **Consulenza legale, fiscale o finanziaria** (strumento, struttura del round, clausole): rinviare a un professionista.

## Output
Scheda come in [pitch-template.md](references/pitch-template.md), con esempio sintetico in [example-pitch.json](references/example-pitch.json). Contratto comune: [contratto comune](../references/vc-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
Non inventare investitori, valutazioni, condizioni, metriche, testimonianze o documenti. Nessun contatto, accordo o trasferimento automatico. Nessuna valutazione, garanzia, previsione o consulenza legale o finanziaria. Separare analisi da raccomandazioni professionali e regole specifiche dei bandi.
