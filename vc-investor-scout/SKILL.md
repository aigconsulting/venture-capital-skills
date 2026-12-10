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
1. **Profilo.** Registrare settore, geografia, stadio e capitale richiesto (importo e valuta). Dati non forniti `null`, mai ipotizzati.
2. **Investitori.** Elencare solo investitori con almeno una fonte (URL o riferimento). Un investitore suggerito dall'utente senza fonte esaminata resta `DICHIARATO`. Non inventare investitori, fondi, persone o portafogli; non completare elenchi "a memoria".
3. **Tipo.** Distinguere investimento diretto (fondo VC, business angel), fondo di fondi, intermediario e altro: sono soggetti diversi con mandati diversi.
4. **Mandato.** Registrare settori, geografie, stadi e ticket (minimo, massimo, valuta) solo dalla fonte esaminata (sito del gestore, tesi, comunicati), con URL e data. Ticket «dichiarati» sono quelli pubblicati dal gestore, non una disponibilità.
5. **Compatibilità.** Per ciascuno dei quattro criteri (`sector`, `geography`, `stage`, `ticket`) indicare `si`, `no` o `non_noto`; `si` solo se il mandato corrispondente è noto da fonte esaminata. La sintesi (`fit_overall`: `compatibile`, `non_compatibile`, `non_noto`) discende dai criteri: `compatibile` solo con quattro `si`. Nessun punteggio, ranking o probabilità di investimento.
6. **Portafoglio e canale.** Registrare portafoglio (se pubblicato) e canale di candidatura pubblico con URL e data; mai indirizzi email o telefoni di persone. Nessun outreach, contatto o invio di documenti.
7. **Stato.** Lo stato di ogni investitore è uno tra `VERIFICATO` (mandato noto da fonte esaminata e datata), `DICHIARATO` (solo segnalazione senza fonte esaminata), `DA_CONFERMARE`, `CONFLITTO_FONTI`, `NON_VERIFICABILE`, `IPOTESI`. `PARZIALE` e `COMPLETO` sono esiti della scheda, non stati. Fonti che danno mandati o ticket incompatibili: stato `CONFLITTO_FONTI`, criterio interessato `non_noto`, nessuna scelta della fonte più recente.
8. **Lacune.** Per ogni investitore non verificato elencare cosa controllare e dove (sito ufficiale, comunicati, registri pubblici).
9. **Validare** con `python3 scripts/validate_scouting.py <scheda.json>` e riportare l'esito (`COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`) con il motivo.

## Output
Scheda come in [scouting-template.md](references/scouting-template.md), con esempio sintetico in [example-scouting.json](references/example-scouting.json). Contratto comune: [contratto comune](../references/vc-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
Non inventare investitori, valutazioni, condizioni o documenti. Nessun contatto, accordo o trasferimento automatico. Nessuna garanzia, probabilità o previsione di finanziamento. Separare analisi da raccomandazioni professionali e regole specifiche dei bandi.
