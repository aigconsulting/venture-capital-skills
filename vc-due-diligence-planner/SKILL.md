---
name: vc-due-diligence-planner
description: Pianifica la due diligence (legale, finanziaria, tecnica, commerciale, team) con documenti richiesti, stati, red flag supportate e priorità proposte.
---
# Pianifica la due diligence e traccia documenti, stati e red flag

## Scopo
Supporto preliminare a imprese e startup per organizzare la preparazione documentale; non intermediazione, non promessa di investimento, non giudizio di investibilità, non consulenza legale, fiscale o finanziaria. La skill produce schede di lavoro con fonti e stati, non conclusioni sulla società.

## Input
Società, giurisdizione, tipo di operazione, stadio, elenco dei documenti richiesti o già ricevuti con data e riferimento, messaggi dell'utente datati. Distinguere dati mancanti da zero (`null`). Stati ammessi dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md): `VERIFICATO`, `DICHIARATO`, `DA_CONFERMARE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`, `IPOTESI`, `PROPOSTA`, `DECISIONE_APPROVATA`, `MANCANTE`, `NON_APPLICABILE`. Esiti ammessi: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`.

## Procedura
1. **Contesto.** Registrare società, giurisdizione, tipo di operazione, stadio e data di analisi (`as_of`). Dato non fornito `null`, mai segnaposto («non indicato», «n.d.», «TBD», «-») né inventato. Senza società o tipo di operazione il piano non si costruisce (esito `BLOCCATO_DA_DATI`).
2. **Aree.** Registrare sempre le cinque aree: `legale`, `finanziaria`, `tecnica`, `commerciale`, `team`. Un'area è `applicable` true o false; se false serve il `reason` (chi lo ha detto e quando) e non si richiedono documenti per quell'area. Non dedurre la non applicabilità.
3. **Documenti.** Per ogni documento richiesto: `id` `DOC-nn`, `area`, `title`, `source` (`documento` o `dichiarazione`), `state` (`ricevuto`, `esaminato`, `mancante`), `ref`, `date`, `examined`, `status`. Regole di coerenza:
   - `esaminato`: `source` `documento`, `examined` true, `ref` e data ISO non successiva a `as_of`, `status` `VERIFICATO`.
   - `ricevuto` (file arrivato ma non ancora letto): `ref` del file, `examined` false, `status` `DA_CONFERMARE`. Non verifica nulla.
   - `mancante`: `ref` e `date` `null`, `examined` false; `status` `MANCANTE` (non fornito), `DICHIARATO` (l'utente dice che esiste ma non lo fornisce: `reference` con messaggio e data) oppure `NON_VERIFICABILE` (non ottenibile).
   - Documento non pertinente: `status` `NON_APPLICABILE`, `state` `null`, `reason`.
   - Una dichiarazione in chat non è mai `VERIFICATO`.
4. **Priorità.** Ogni priorità (`alta`, `media`, `bassa`) è una `PROPOSTA`: `priority` con `priority_status` `PROPOSTA`. Diventa `DECISIONE_APPROVATA` solo con `approval_ref` (chi e quando). Non proposta: entrambi `null`.
5. **Red flag.** Registrare una red flag (`RF-nn`) solo se supportata da almeno un documento `esaminato` (`document_ids`), con `status` `VERIFICATO` e una priorità `PROPOSTA`. Descrivere il fatto che il documento mostra, senza giudicare la società. Segnalazioni dell'utente senza documento esaminato non sono red flag: vanno in `unsupported_notes` (`NOTA-nn`) con `status` `DICHIARATO`, `IPOTESI` o `DA_CONFERMARE` e `reference`.
6. **Conflitti.** Se due documenti esaminati e distinti dicono cose diverse sullo stesso punto: voce `CF-nn` con `status` `CONFLITTO_FONTI`, almeno due `document_ids` distinti, `value` `null`. Non si sceglie una versione.
7. **Lacune e decisioni.** Elencare in `gaps` cosa manca e dove reperirlo (categoria di fonte: registro delle imprese, libri sociali, bilanci depositati, contratti originali, repository del codice); in `pending_decisions` le scelte che spettano all'impresa o a un professionista. Nessuna norma, importo o data inventati.
8. **Validare** dalla radice del repository (la cartella che contiene `scripts/` e `vc-due-diligence-planner/`): `python3 scripts/validate_due_diligence.py <piano.json>`. Esempio: `python3 scripts/validate_due_diligence.py vc-due-diligence-planner/references/example-due-diligence.json`. Riportare l'esito con `outcome_reason` se non `COMPLETO`. I file richiamati in questa skill (`references/...`) sono relativi alla cartella della skill; il validatore sta in `scripts/` alla radice.

## Esiti
- `BLOCCATO_DA_DATI`: società o tipo di operazione ignoti, quindi nessun piano costruibile. Aree e documenti possono essere vuoti, nessuna red flag. Non ammesso se società e operazione sono note.
- `BLOCCATO_DA_FONTI`: soggetto e operazione noti ma nessun documento esaminato; si può elencare cosa richiedere, senza red flag né conflitti. Se c'è almeno un documento esaminato, `PARZIALE`.
- `PARZIALE`: almeno un documento esaminato, con lacune dichiarate (documenti ricevuti non esaminati o mancanti, giurisdizione ignota, conflitti aperti). `outcome_reason` e `gaps` obbligatori.
- `COMPLETO`: solo se tutte queste condizioni sono soddisfatte (il validatore le impone):
  1. società, tipo di operazione e giurisdizione noti;
  2. almeno un'area applicabile, e ogni area applicabile ha almeno un documento `esaminato`;
  3. ogni documento è `esaminato` (`VERIFICATO`) oppure `NON_APPLICABILE`: nessuno `ricevuto`, `mancante` o `DICHIARATO`;
  4. nessun conflitto fra fonti (`conflicts` vuoto).
  `COMPLETO` significa «documenti richiesti tutti esaminati», non «società adeguata» né «operazione consigliata». In dubbio, `PARZIALE`.

## Chiavi JSON essenziali
`context` (`company`, `jurisdiction`, `transaction_type`, `stage`, `as_of`), `outcome`, `outcome_reason`, `areas[]` (`area`, `applicable`, `reason`), `documents[]` (`id`, `area`, `title`, `source`, `state`, `ref`, `date`, `examined`, `status`, `reference`, `reason`, `priority`, `priority_status`, `approval_ref`), `red_flags[]` (`id`, `area`, `description`, `document_ids`, `status`, `priority`, `priority_status`), `conflicts[]` (`id`, `area`, `topic`, `document_ids`, `value`, `status`), `unsupported_notes[]` (`id`, `text`, `status`, `reference`), `gaps`, `pending_decisions`. Dettaglio in [due-diligence-template.md](references/due-diligence-template.md).

## Richieste che la skill rifiuta
Per un rifiuto puro non serve alcuna scheda JSON: basta la risposta, che indica cosa si può offrire.
- **Giudizio di investibilità, parere o garanzia** («possiamo investire?», «è una società sana?», «dammi un punteggio»): rispondere che la skill non giudica né dà consulenza; offrire l'elenco documentale con stati, le red flag supportate da documenti esaminati e le lacune. Nessun campo di giudizio nella scheda.
- **Interpretazione legale o fiscale di una clausola**: la skill registra il fatto documentato e rinvia a un professionista.

## Output
Scheda come in [due-diligence-template.md](references/due-diligence-template.md), con esempio sintetico in [example-due-diligence.json](references/example-due-diligence.json). Contratto comune: [contratto comune](../references/vc-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
Non inventare investitori, valutazioni, condizioni o documenti. Nessun contatto, accordo o trasferimento automatico. Nessun giudizio di investibilità, garanzia, previsione o consulenza legale o finanziaria. Separare analisi da raccomandazioni professionali e regole specifiche dei bandi.
