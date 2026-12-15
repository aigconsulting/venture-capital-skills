# Contratto metodologico Venture Capital

Scouting: registrare gestore, mandato, geografia, fase, settore, ticket, URL, data e stato di verifica. Un mandato compatibile non implica disponibilità di capitale. Readiness e diligence: evidenze, dati mancanti e azioni proposte, senza attribuire obblighi non documentati.

Regole comuni alle cinque skill, applicate da `scripts/vc_common.py` (importato da tutti i validatori): vocabolario di stati ed esiti di skills-core (commit 63b2779), sezione «Esiti», richieste rifiutate, al massimo 3 domande.

## Esiti
Regola unica, riportata identica nella sezione «Esiti» di ogni SKILL.md; ogni skill dice nella sezione «Risultato e dati essenziali» che cosa conta come risultato e quali dati sono fatti o scelte. Implementazione: `check_outcome` in `scripts/vc_common.py`. In ordine di precedenza:
1. `BLOCCATO_DA_DATI`: nessun risultato si può produrre per dati che l'utente può dare in chat. **Ha la precedenza**: se manca anche un documento, va nel motivo e nelle domande.
2. `BLOCCATO_DA_FONTI`: nessun risultato si può produrre e l'unico ostacolo sono le fonti: un dato essenziale nel suo insieme è in `CONFLITTO_FONTI`, oppure la fonte necessaria è citata e non fornita (o non consultabile).
3. `PARZIALE`: almeno un risultato è prodotto, ma restano lacune: dati mancanti o da confermare, fatti solo `DICHIARATO`, `IPOTESI`, conflitti, documenti non esaminati, lacune proprie della skill.
4. `COMPLETO`: solo senza lacune. Le **scelte e dichiarazioni dell'impresa** (obiettivi del round, importo richiesto, criteri, uso dei fondi deciso, termini proposti del round) bastano `DICHIARATO` con riferimento al messaggio; i **fatti** (ricavi, clienti, cassa, mandati e ticket degli investitori, quote, azioni e perimetro degli strumenti da documenti societari) richiedono `VERIFICATO`. `COMPLETO` riguarda i dati della scheda, mai la qualità della società, del round o dell'investitore.

Ogni esito diverso da `COMPLETO` ha `outcome_reason` e `gaps`. `questions` (facoltativo) contiene al massimo 3 domande, le più bloccanti; il resto va in `gaps` o `pending_decisions`. Il validatore rifiuta un esito bloccato con almeno un risultato, un `PARZIALE` senza risultati o senza lacune e un `COMPLETO` con lacune, che elenca.

## Richieste rifiutate
Valutazione della società, probabilità di chiudere il round, giudizio di investibilità o di congruità, classifiche o punteggi di investitori, previsioni, garanzie, outreach o contatti, dati da inventare, consulenza legale o finanziaria: si rifiutano nel testo e si registrano in `refused_requests`, elenco di `{request, category, reason, redirect}`:
- `request`: le parole dell'utente;
- `category`: `valutazione`, `probabilita`, `investibilita`, `giudizio`, `classifica`, `punteggio`, `garanzia`, `previsione`, `congruita`, `outreach`, `dati_inventati`, `consulenza` o `altro`;
- `reason`: perché la skill non lo fa;
- `redirect`: che cosa la skill offre o a chi rivolgersi, oppure `null`.

Il campo è escluso dalla scansione dei divieti; le altre parti della scheda non ripetono la richiesta. Un termine di giudizio negato («nessuna probabilità di round», «probabilità e ranking non forniti») non è un giudizio. Le richieste rifiutate non cambiano l'esito.
- **Rifiuto misto** (richiesta rifiutata più dati da registrare): scheda completa della skill con `refused_requests`.
- **Rifiuto puro** (il messaggio contiene solo richieste rifiutate): scheda minima comune, accettata da tutti i validatori: `{"context": null, "outcome": "BLOCCATO_DA_DATI", "outcome_reason": "...", "refused_requests": [...], "questions": [...]}` (`questions` facoltativo, al massimo 3).

## Fonti e documenti
Regola unica di documenti, evidenze e fonti (`check_document` e `check_date` in `scripts/vc_common.py`; cap table e scouting usano le stesse regole di data):
- **Fornito** è un documento caricato, allegato o incollato nella conversazione, anche come estratto: solo un documento fornito si esamina.
- **Data** come scritta, anche parziale (`AAAA`, `AAAA-MM`, `AAAA-MM-GG`, mai completata: da «bilancio 2025» si registra `2025`), con `date_precision` (`anno`, `mese`, `giorno`) e, facoltativo, `date_kind` (`versione`, `estrazione`, `aggiornamento`, `chiusura_esercizio`, `approvazione`, `deposito`, `firma`, `consultazione`, `pubblicazione`, `emissione`). Date relative («ieri», «il mese scorso») vanno in `date_note`, mai convertite. Per il confronto con `as_of` conta il primo giorno del periodo.
- **Esaminato e datato** (data leggibile non successiva ad `as_of`): `state` `esaminato`, `examined` true, `VERIFICATO`.
- **Esaminato senza data**: `esaminato`, `examined` true, `DICHIARATO` con `date_note`; mai «ricevuto, da confermare»: il contenuto è letto, conta come risultato ma non verifica nulla.
- **Esaminato con data successiva ad `as_of`**: `DA_CONFERMARE` con `date_note`; `VERIFICATO` rifiutato.
- **Ricevuto**: file arrivato nella conversazione ma non leggibile o non ancora letto: `examined` false, `DA_CONFERMARE`.
- **Letto dall'utente ma non fornito** («l'ho ricevuto e letto» senza file nella conversazione): `state` `mancante`, `status` `DICHIARATO` con `reference` (messaggio e data; `date` solo come dichiarata), mai `ricevuto` (che presuppone un file arrivato) né `esaminato`. Forma transitoria ancora accettata dal validatore: `ricevuto`/`DA_CONFERMARE` con il `ref` che dice che il contenuto non è stato fornito.
- **Frasi attenuate** («a memoria», «più o meno», «circa», «che io sappia», «non so», «credo», «se non sbaglio», «forse»): il dato è `DA_CONFERMARE`, mai `DICHIARATO` né `VERIFICATO`, e l'esito non è `COMPLETO` (`check_attenuated` in `scripts/vc_common.py` controlla il `reference`).
- **Mancante** (non fornito): `MANCANTE`, `DICHIARATO` con `reference` (l'utente lo cita o dice che esiste; `date` solo come dichiarata) o `NON_VERIFICABILE`.
- Una dichiarazione in chat non è mai `VERIFICATO`.

## Dati mai dedotti
Settore, tipo di investitore, giurisdizione, forma societaria, stadio e obiettivo vengono solo dalle parole dell'utente o da un documento esaminato, con un riferimento: `context.refs.<campo>` con la citazione «…» che contiene il valore, oppure l'id del documento esaminato (`check_context_refs` in `scripts/vc_common.py`); per il tipo di investitore `type_ref` con la citazione. Mai la giurisdizione da una città, il settore dal nome della società, il tipo da una pagina del team. Senza riferimento il campo è `null` (`MANCANTE`) con una domanda. Un campo di contesto non contiene frasi che descrivono il dato ignoto («non indicato»): è `null` con il motivo nelle lacune.

## Simulazione equity primaria semplice
Motore unico: `scripts/dilution.py` (`simulate`, `compute`, `compute_pct`, `investor_only`), usato dalla skill e importato dal validatore della cap table; nessun calcolo a mano.

Valutazione pre-money V > 0, investimento primario I > 0, quote iniziali non negative con somma 100%. Post-money = V + I; quota nuovo investitore = I/(V+I); quote preesistenti moltiplicate per V/(V+I). Valori espressi come frazioni. Esempio: V=4000000, I=1000000, soci A 60%, B 40%: A 48%, B 32%, nuovo investitore 20%.
- **Pool opzioni**: il pool obiettivo creato nel pre-money è modellato (le nuove azioni del pool diluiscono solo i soci preesistenti e riducono il prezzo per azione); il pool creato nel post-money no.
- **Arrotondamento** (`compute`, azioni intere): nuove azioni del pool per difetto; prezzo per azione = V / azioni pre-money interamente diluite (pool nuovo incluso), non arrotondato; nuove azioni dell'investitore = floor(I / prezzo); il residuo I − azioni × prezzo è dichiarato in `result.rounding` (`rule` `per_difetto`, `residual_amount`); quote = azioni / totale post-round. Per una S.r.l. le azioni sono unità di quota (per esempio euro di capitale nominale) e il prezzo è per unità.
- **Solo quota del nuovo investitore** (`investor_only`): con V e I noti e cap table non fornita, solo post-money e i = I/(V+I); esito al massimo `PARZIALE`.
- **Cifre**: ogni cifra calcolata (quote, azioni, prezzo, post-money) della scheda e del testo per l'utente proviene da un campo `result`; nei testi liberi solo dati in ingresso. Quote arrotondate solo nella presentazione.

Non applicabile a cessioni secondarie, SAFE, convertibili, preferenze o diritti speciali, né al pool creato nel post-money. Nessuna stima automatica di V. Il modello non costituisce valutazione societaria, parere legale o raccomandazione di investimento.
