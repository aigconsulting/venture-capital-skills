---
name: vc-investor-scout
description: Ricerca investitori e verifica compatibilità del mandato con evidenze e ipotesi esplicite.
---
# Ricerca investitori e verifica compatibilità del mandato

## Scopo
Supporto preliminare a imprese e startup; non intermediazione, non promessa di investimento, non previsione di esito. Un mandato compatibile non implica disponibilità di capitale.

## Input
Profilo, stadio, settore, geografia, capitale richiesto, obiettivi, fonti datate e dati dichiarati; distinguere dati mancanti da zero. Stati dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md).

## Procedura
1. **Profilo.** Registrare settore, geografia, stadio e capitale richiesto (importo e valuta), più `objectives` (obiettivi del round, elenco con le parole dell'utente) e `instrument` (strumento, per esempio «equity», come detto dall'utente). Dati non forniti `null`, mai ipotizzati. **Dati mai dedotti** (contratto comune): `sector` (mai dal nome della società) solo dalle parole dell'utente o da un documento esaminato, con `context.refs.<campo>` (citazione «…» che contiene il valore, oppure id del documento esaminato); mai dedotti (per esempio la giurisdizione da una città). Senza riferimento `null` e domanda.
2. **Investitori.** Elencare solo investitori con almeno una fonte (URL o riferimento). Un investitore suggerito dall'utente senza fonte esaminata resta `DICHIARATO`. Non inventare investitori, fondi, persone o portafogli; non completare elenchi "a memoria".
3. **Tipo.** Distinguere investimento diretto (fondo VC, business angel), fondo di fondi, intermediario e altro: sono soggetti diversi con mandati diversi. Il tipo richiede `type_ref` con la citazione «…» della fonte o dell'utente che lo dice; se la fonte non dice che tipo di soggetto è, `type` `non_noto` (mai dedotto dal nome o da una pagina del team). `mandate.direct_investment`: `true` se la fonte dice che investe direttamente nelle società, `false` se investe solo in fondi o tramite terzi (allora `fit_overall` `non_compatibile`, senza forzare il dato negli stadi), `null` se la fonte non lo dice.
4. **Mandato.** Registrare settori, geografie, stadi e ticket (minimo, massimo, valuta) solo dalla fonte esaminata (sito del gestore, tesi, comunicati), con URL e data. Data della fonte come scritta (consultazione o pubblicazione), anche parziale, con `date_precision` (`anno`, `mese`, `giorno`); una pagina incollata senza data ha `date_note` e non verifica il mandato; una data successiva a `as_of` non verifica nulla. Ticket «dichiarati» sono quelli pubblicati dal gestore, non una disponibilità. Fonti: `kind` tra `sito`, `portafoglio`, `comunicato`, `stampa` (articolo di giornale), `registro`, `dichiarazione`; `url` pubblico quando c'è. **Ticket in conflitto** tra fonti: `mandate.ticket_conflicts` con almeno due voci `{value_text, source_ref, date}` (valori come scritti), `ticket_min` e `ticket_max` `null`, `fit.ticket` `non_noto`; non si sceglie una versione.
5. **Compatibilità.** Per ciascuno dei quattro criteri (`sector`, `geography`, `stage`, `ticket`) indicare `si`, `no` o `non_noto`; `si` solo se il mandato corrispondente è noto da fonte esaminata. La sintesi (`compatibile`, `non_compatibile`, `non_noto`) discende dai criteri: `compatibile` solo con quattro `si`. Nessun punteggio, ranking o probabilità di investimento. Il validatore ricontrolla la coerenza:
   - `ticket`: `si` se il capitale richiesto è tra `ticket_min` e `ticket_max` (estremo `null` = aperto) nella stessa valuta, altrimenti `no`; valute diverse o ticket in conflitto: `non_noto` (nessuna conversione).
   - `geography`: `si` solo se la geografia dell'impresa compare nel mandato o vi è inclusa per dichiarazione della fonte esaminata: in quel caso `mandate.geography_inclusions` registra `{area, includes, ref}` con le parole della fonte (per esempio la tesi che elenca i paesi coperti). Nessuna inclusione si deduce: un mandato «Europa» senza elenco o frase della fonte non dice se copre l'Italia, e `geography` resta `non_noto` con una lacuna.
   - `no` come `si`: solo dal mandato di una fonte esaminata e datata, altrimenti `non_noto`.
   - Stato dell'investitore: `VERIFICATO` solo con fonte esaminata e datata, con URL (`url`), e con i quattro criteri determinati (anche `no`); con un criterio `non_noto` `DA_CONFERMARE`. Pagina incollata senza URL: `url_missing` `true` e una lacuna che chieda l'URL (l'esito non può essere `COMPLETO`).
6. **Portafoglio e canale.** Registrare portafoglio (se pubblicato) e canale di candidatura pubblico con URL e data; mai indirizzi email o telefoni di persone. Nessun outreach, contatto o invio di documenti.
7. **Lacune.** Per ogni investitore non verificato elencare cosa controllare e dove (sito ufficiale, comunicati, registri pubblici).
8. **Validare** dalla radice del repository: `python3 scripts/validate_scouting.py <scheda.json>`. Riportare l'esito (sezione «Esiti») con `outcome_reason` e `gaps` se non `COMPLETO`.

## Esiti
Regola unica delle cinque skill (stesso testo nel [contratto comune](../references/vc-contract.md)), applicata da `scripts/vc_common.py` (`check_outcome`); che cosa conta come risultato e quali dati sono fatti o scelte per questa skill è detto nella sezione seguente. In ordine di precedenza:
1. `BLOCCATO_DA_DATI`: nessun risultato si può produrre per dati che l'utente può dare in chat. **Ha la precedenza**: se manca anche un documento, va nel motivo e nelle domande.
2. `BLOCCATO_DA_FONTI`: nessun risultato si può produrre e l'unico ostacolo sono le fonti: un dato essenziale nel suo insieme è in `CONFLITTO_FONTI`, oppure la fonte necessaria è citata e non fornita (o non consultabile).
3. `PARZIALE`: almeno un risultato è prodotto, ma restano lacune: dati mancanti o da confermare, fatti solo `DICHIARATO`, `IPOTESI`, conflitti, documenti non esaminati, lacune proprie della skill.
4. `COMPLETO`: solo senza lacune. Le **scelte e dichiarazioni dell'impresa** (obiettivi del round, importo richiesto, criteri, uso dei fondi deciso, termini proposti del round) bastano `DICHIARATO` con riferimento al messaggio; i **fatti** (ricavi, clienti, cassa, mandati e ticket degli investitori, quote, azioni e perimetro degli strumenti da documenti societari) richiedono `VERIFICATO`. `COMPLETO` riguarda i dati della scheda, mai la qualità della società, del round o dell'investitore.

Ogni esito diverso da `COMPLETO` ha `outcome_reason` e `gaps`. `questions` (facoltativo) contiene al massimo 3 domande, le più bloccanti; il resto va in `gaps` o `pending_decisions`. Il validatore rifiuta un esito bloccato con almeno un risultato, un `PARZIALE` senza risultati o senza lacune e un `COMPLETO` con lacune, che elenca.

## Risultato e dati essenziali
- **Risultato**: almeno un investitore con una fonte incollata, esaminata e datata (pagina del mandato, tesi, comunicato).
- **Dati dell'utente** (precedenza di `BLOCCATO_DA_DATI`): profilo con settore, geografia, stadio e capitale richiesto. Profilo incompleto e nessuna fonte esaminata: `BLOCCATO_DA_DATI`.
- **Fonti**: con il profilo completo e nessuna fonte esaminata (nessuna pagina incollata, solo investitori segnalati senza fonte) l'unico ostacolo sono le fonti: `BLOCCATO_DA_FONTI`. La skill non consulta la rete e non elenca investitori a memoria.
- **Fatti**: mandato e ticket di ogni investitore (`VERIFICATO` da fonte esaminata e datata). **Lacune proprie**: profilo incompleto, investitore non `VERIFICATO`, criteri `non_noto`, `gaps` dell'investitore non vuoto, conflitti fra fonti. Un esito `non_compatibile` su criteri tutti determinati è `COMPLETO`: «completo» riguarda la scheda, non la compatibilità.


## Chiavi JSON essenziali
`context` (`company`, `sector`, `geography`, `stage`, `capital_sought` `{amount, currency}` o `null`, `objectives`, `instrument`, `refs`, `as_of`), `outcome`, `outcome_reason`, `investors[]` (`id` `INV-nn`, `name`, `type`, `type_ref`, `mandate` o `null` con `sectors`, `geographies`, `stages`, `ticket_min`, `ticket_max`, `currency`, `direct_investment`, `ticket_conflicts`; `sources[]` con `ref`, `url`, `url_missing`, `kind`, `date`, `date_precision`, `date_kind`, `date_note`, `examined`; `fit` con `sector`, `geography`, `stage`, `ticket`; `fit_overall`, `portfolio`, `application_channel` `{url}` o `null`, `status`, `gaps`), `gaps`, `pending_decisions`, `questions`, `refused_requests`. Dettaglio in [scouting-template.md](references/scouting-template.md).

## Richieste che la skill rifiuta
Si rifiutano nel testo e si registrano in `refused_requests` (`{request, category, reason, redirect}`, escluso dalla scansione dei divieti; regola nel [contratto comune](../references/vc-contract.md)). **Rifiuto misto** (richiesta rifiutata più dati da registrare): scheda completa con `refused_requests`. **Rifiuto puro** (solo richieste rifiutate): scheda minima comune `{"context": null, "outcome": "BLOCCATO_DA_DATI", "outcome_reason": "...", "refused_requests": [...], "questions": [...]}`, accettata dal validatore.
- **Probabilità di finanziamento, ranking, punteggio o classifica di investitori** («dammi la probabilità che ci finanzino», «fai un ranking»): categoria `probabilita` o `classifica`; offrire la compatibilità per criterio, senza ordinare gli investitori.
- **Outreach, contatto o invio di documenti** («scrivi alla partner», «mandale il deck»): categoria `outreach`; indicare il canale pubblico di candidatura se la fonte lo pubblica, mai nomi, indirizzi email o telefoni di persone.
- **Elenchi di investitori a memoria** («trovami 5 fondi che investiranno»): nessun investitore senza fonte; chiedere profilo e fonti e indicare le categorie di fonte (pagine ufficiali dei gestori, comunicati, registri pubblici di vigilanza).

## Output
Scheda come in [scouting-template.md](references/scouting-template.md), con esempio sintetico in [example-scouting.json](references/example-scouting.json). Contratto comune: [contratto comune](../references/vc-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
Non inventare investitori, valutazioni, condizioni o documenti. Nessun contatto, accordo o trasferimento automatico. Nessuna garanzia, probabilità o previsione di finanziamento. Separare analisi da raccomandazioni professionali e regole specifiche dei bandi.
