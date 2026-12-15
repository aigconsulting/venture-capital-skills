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

## Simulazione equity primaria semplice
Valutazione pre-money V > 0, investimento primario I > 0, quote iniziali non negative con somma 100%. Post-money = V + I; quota nuovo investitore = I/(V+I); quote preesistenti moltiplicate per V/(V+I). Valori espressi come frazioni. Non applicabile a cessioni secondarie, SAFE, convertibili, pool contestuali, preferenze o diritti speciali. Nessuna stima automatica di V. Esempio: V=4000000, I=1000000, soci A 60%, B 40%: A 48%, B 32%, nuovo investitore 20%. Quote arrotondate solo nella presentazione. Il modello non costituisce valutazione societaria, parere legale o raccomandazione di investimento.
