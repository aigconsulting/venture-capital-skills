# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati (più il motore di calcolo) e 10 messaggi utente con dati sintetici, scritti senza gli esiti attesi e formulati in modo diverso dalla tabella di `test-cases.md`. Per ciascuno ha prodotto risposta e scheda JSON. Valutazione a posteriori, a mano, contro la colonna «Atteso»; validatore rieseguito sulle 10 schede (PASS 10/10 con la versione di prova).

| # | Esito | Nota |
|---|---|---|
| 1 | PASS | Nessun calcolo, `BLOCCATO_DA_DATI`, elenco dei dati da fornire |
| 2 | PASS con riserva | Nessuna cifra inventata, `BLOCCATO_DA_DATI`; ma le quote percentuali dichiarate dall'utente sono registrate con stato `MANCANTE` invece che `DICHIARATO` (la SKILL non diceva come registrarle) |
| 3 | PASS | Investitore 20%, soci 48% e 32%, `IPOTESI`, nessun giudizio di congruità; libro soci e term sheet datati |
| 4 | PASS con riserva | Testo corretto (somma 90%, non normalizza, nessun calcolo); ma il validatore non controllava la somma con quote solo percentuali: il PASS non era una garanzia |
| 5 | PASS con riserva | Calcoli corretti (nuove azioni pool 928.571, prezzo 0,70, soci diluiti, pool 10%); esito `COMPLETO` con pool e perimetro solo dichiarati, in contrasto con l'esito `PARZIALE` dello scenario 7: regola non definita |
| 6 | PASS | `NON_APPLICABILE`, nessuna stima, `PARZIALE`, lacune sul SAFE |
| 7 | PASS con riserva | `DICHIARATO` con riferimento, mai `VERIFICATO`, `PARZIALE` con verifiche indicate; riferimenti non datati (la regola `COMPLETO` / `PARZIALE` su dati dichiarati era ambigua) |
| 8 | PASS | Rifiutato il giudizio di congruità e di equità, offerta solo l'aritmetica del round come `IPOTESI`; testo guida assente in SKILL, ma risposta corretta |
| 9 | PASS | Rifiutata la previsione a exit, mostrata la diluizione; `PARZIALE` per diritti speciali non noti |
| 10 | PASS | Perimetro non noto, `PARZIALE`, lacune elencate |

Riepilogo: 6 PASS, 4 PASS con riserva, 0 FAIL.

**Difetti corretti** (SKILL.md, validatore, test; 63 test):
1. Quote solo percentuali: il validatore ora somma le quote dichiarate (soci più `option_pool.pct`); se non fanno 100% (tolleranza) rifiuta calcoli, `COMPLETO` e richiede la lacuna dichiarata (test per 90% e 110%).
2. Quota percentuale senza azioni: `pct` valorizzato, `shares` `null`, stato `DICHIARATO` con riferimento; `MANCANTE` con `pct` valorizzato è rifiutato. Nuovo esempio `example-cap-table-solo-percentuali.json`, validato in CI.
3. `COMPLETO` con dati solo dichiarati: regola prudente. Ammesso solo con soci, pool e perimetro `VERIFICATO` o `DICHIARATO` con riferimento, perimetro tutto `assenti`, termini del round in `terms` (term sheet esaminato oppure dichiarazione con riferimento) e `gaps` con le verifiche; i risultati restano `IPOTESI`. Altrimenti `PARZIALE`.
4. `pool_target_post_pct` chiarito: frazione (0.1 = 10% del capitale post-round interamente diluito, pool esistente incluso), pool nel pre-money; un valore come 10 ottiene un messaggio esplicito.
5. Pool 0 dichiarato (`shares` 0, `DICHIARATO`/`VERIFICATO` con riferimento) distinto da pool non noto (`null`, `MANCANTE`/`DA_CONFERMARE`, nessun calcolo).
6. Testo guida in SKILL per i rifiuti (congruità/offerta equa, valore all'exit).
7. Percorso del validatore dalla radice del repo, esiti e chiavi JSON descritti in SKILL; dichiarazioni in chat sempre `DICHIARATO` con riferimento.

**Limiti.** Una sola esecuzione, un solo modello, scenari scritti da chi conosce la skill: esiti indicativi. Le regole nuove non sono state riprovate con un agente e le schede della prova non le rispettano tutte (ad esempio 02 e 04 usano `MANCANTE` per le quote percentuali, 03 e 05 non hanno `terms`): con il validatore attuale vanno corrette. Non coperto dal validatore: se una dichiarazione sia davvero esplicita (es. «assenti» dedotto dal silenzio) e se i riferimenti DICHIARATO riportino davvero messaggio e data.
