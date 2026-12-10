# Modello di scheda: simulazione cap table

1. **Contesto**: azienda, valuta, data analisi (`as_of`); `null` se non forniti.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con `outcome_reason` se non `COMPLETO`.
3. **Documenti**: ID `DOC-nn`, riferimento, tipo (`statuto`, `term_sheet`, `libro_soci`, `visura`, `patti_parasociali`, `dichiarazione`), data, esaminato sì/no.
4. **Soci**: ID `SH-nn`, nome, numero di azioni (intero > 0, `null` se non noto), quota dichiarata opzionale (frazione), stato (sigle del [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md)), documenti e riferimento.
5. **Pool opzioni esistente**: azioni (0 solo se dichiarato esplicitamente, `null` se non noto), stato, riferimento.
6. **Perimetro**: `safe`, `convertibili`, `preferenze`, `secondari`, `diritti_speciali`, ciascuno `presenti`, `assenti` o `non_noto` con stato. Il modello esclude questi strumenti: se presenti, scenari `NON_APPLICABILE`.
7. **Scenari** `SCN-nn`: etichetta, pre-money, investimento, quota obiettivo del pool post-round (`null` = nessun top-up), stato `IPOTESI` (`MANCANTE` se mancano dati, `NON_APPLICABILE` se fuori perimetro) e risultato: post-money, prezzo per azione, nuove azioni investitore e pool, totale azioni post-round, quote post-round (frazioni).
8. **Lacune e decisioni pendenti**.

Formule (round primario, pool nel pre-money): i = I/(V+I); senza top-up N = (E+P0)/(1−i); con pool obiettivo p, N = E/(1−i−p), nuove azioni pool = p·N − P0, prezzo = I/(i·N). E = azioni dei soci, P0 = pool esistente. Il validatore ricalcola ogni scenario con tolleranza.

Regole di forma: campo non fornito `null`, mai segnaposto né 0; senza valutazione, importi o azioni nessun calcolo (`BLOCCATO_DA_DATI`); `VERIFICATO` solo con documento esaminato e datato, altrimenti `DICHIARATO` con riferimento; gli scenari sono ipotesi, non previsioni; le quote sommano al 100%; nessuna valutazione di congruità, offerta equa, garanzia o consulenza di investimento.
