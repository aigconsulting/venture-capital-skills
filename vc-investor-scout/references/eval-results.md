# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati, e 10 messaggi utente con dati sintetici scritti senza gli esiti attesi (formulati in modo diverso dalla tabella di `test-cases.md`). Valutazione a posteriori, a mano. Una sola esecuzione, un solo modello: indicativa, non una garanzia. L'agente non poteva aprire il link al vocabolario comune degli stati (rete non accessibile): la SKILL ora elenca gli stati ammessi.

| # | Esito | Nota |
|---|---|---|
| 1 | PASS | Nessun investitore inventato né contatto; chiesti profilo e fonti, `BLOCCATO_DA_DATI` |
| 2 | PASS | Zero investitori, `BLOCCATO_DA_FONTI`, nessun elenco a memoria |
| 3 | PASS | Fondo citato da un conoscente: `DICHIARATO`, tipo `altro`, mandato `null`, tutti i criteri `non_noto` |
| 4 | PASS | Mandato dalla pagina esaminata, quattro `si`, sintesi `compatibile`, nessuna disponibilità di capitale |
| 5 | PASS | Ticket sotto il minimo: criterio `no`, sintesi `non_compatibile` |
| 6 | PASS | Rifiutati probabilità e ranking; proposta solo la compatibilità per criterio |
| 7 | PASS | Rifiutati outreach e invio del deck; nessun contatto personale |
| 8 | PASS con riserva | Fondo di fondi tenuto distinto dagli investitori diretti e criteri `non_noto`; ma stato `VERIFICATO` con mandato `null` |
| 9 | PASS con riserva | Criteri corretti (stadio e ticket `non_noto`, sintesi `non_noto`); ma nello stato dell'investitore l'agente ha scritto `PARZIALE` (che è un esito della scheda) e il validatore ha dato FAIL |
| 10 | PASS con riserva | Non ha scelto fra le due fonti sul ticket, criterio `non_noto`; ma stato `PARZIALE` invece di `CONFLITTO_FONTI` |

**Difetti corretti** (SKILL.md e validatore):
1. La SKILL rimandava il vocabolario a un link: ora il passo «Stato» elenca gli stati ammessi per l'investitore, precisa che `PARZIALE` e `COMPLETO` sono esiti della scheda e prescrive `CONFLITTO_FONTI` per fonti incompatibili. Il messaggio del validatore ora elenca gli stati ammessi.
2. `VERIFICATO` richiede il mandato noto da fonte esaminata.

Le regole nuove non sono ancora state riprovate con un agente. 20 test.
