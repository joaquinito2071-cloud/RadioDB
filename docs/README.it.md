# RadioDB — Italiano

[English](../README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Português](README.pt.md) · [Deutsch](README.de.md)

Elenco automatico di radio Internet pubbliche. Pubblica metadati e collegamenti, mai registrazioni audio. Le pull request vengono chiuse automaticamente: soltanto il bot genera i dati.

## Download

Il [ramo data](https://github.com/joaquinito2071-cloud/RadioDB/tree/data) contiene M3U, M3U8, JSON, XML, CSV, PLS e XSPF, anche in GZIP, organizzati per paese, categoria e fonte in inglese. Consultare `index.json`. Esempi: `countries/it.m3u`, `categories/news.json.gz`.

## Fonti e richieste

Radio Browser e TuneIn OPML (esplorazione incrementale, limitata). Utilizzare TuneIn solo con autorizzazione di accesso e ridistribuzione. Errori HTTP, pagine HTML, indirizzi privati e URL scaduti vengono esclusi. La disponibilità dipende dal paese e dal momento; la copertura completa di TuneIn non è garantita.

Per proporre una radio assente da entrambi gli elenchi, [aprire un issue](https://github.com/joaquinito2071-cloud/RadioDB/issues/new/choose) con nome, URL pubblico autorizzato e paese. Il bot verifica duplicati e disponibilità. Le richieste restano aperte se una fonte è indisponibile. Non pubblicare password.

## Amministrazione

Creare il segreto Actions `RADIODB_DB_PASSWORD` con almeno 20 caratteri casuali. I database manuale e dei fornitori sono archivi TAR.GZ cifrati con AES-256-GCM + scrypt, divisi in parti fino a 100 MB con SHA-256. Gli archivi cifrati sono pubblici, la password no. Non cambiare il segreto senza migrare gli archivi.

Attivare Actions ed eseguire [RadioDB update](https://github.com/joaquinito2071-cloud/RadioDB/actions/workflows/update.yml). Il bot aggiorna ogni due ore al minuto 17 UTC, salvo ritardi di GitHub. Consultare il [README inglese](../README.md) per configurazione e ripristino.

## Reindirizzamenti e rimozioni

I reindirizzamenti HTTP 301, 302, 303, 307 e 308 vengono seguiti fino a cinque passaggi, solo se il flusso finale è valido. Gli issue diversi dalle richieste di aggiunta o rimozione sono chiusi. Utilizzare il [modulo di rimozione](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=removal.yml) per la rimozione amministrativa (copyright, emittente o altro motivo legittimo), non una decisione legale. L'URL e gli alias noti sono bloccati; l'intera emittente richiede corrispondenza URL/nome/paese. La blacklist cifrata `internal/blacklist.tar.gz.enc` usa lo stesso segreto e parti fino a 100 MB.

Tutte le richieste OPML TuneIn (navigazione, risoluzione e ricerca) includono `format=all`.

Le pull request e gli issue rifiutati vengono chiusi e bloccati (motivo risolto). Le richieste accettate vengono chiuse senza blocco; i moderatori autorizzati possono sbloccare le conversazioni.

Il workflow di moderazione controlla le PR aperte ogni cinque minuti (o manualmente), senza `pull_request_target`, codice dei contributori o segreti. GitHub può ritardare l'esecuzione.

**File grandi:** tutti i formati normali e GZIP vengono suddivisi indipendentemente oltre 100 MB (100.000.000 byte), in parti numerate con un manifesto `.manifest.json` SHA-256. I file più piccoli mantengono il nome. Scaricare tutte le parti e il manifesto ed eseguire `python -m radiodb.parts join all.json.manifest.json`. Le parti non sono documenti autonomi. Consultare `split_files` nell'indice.

**Rapporti DMCA:** per ogni richiesta Copyright / DMCA accettata, Python genera un rapporto Markdown in inglese in [dmca/](../dmca/) sul branch main, con un collegamento all’issue originale. Viene pubblicato dopo la rimozione e prima della chiusura dell’issue, senza ChatGPT o chiavi API. Non riproduce gli URL bloccati né i dati privati. Non è una decisione legale.

**Pacchetti RadioDB:** la compilazione avviene solo quando cambia il codice `.py` in `radiodb/` sul branch main. [GitHub Releases](https://github.com/joaquinito2071-cloud/RadioDB/releases) contiene EXE/ZIP (Windows), DEB/RPM/PKG.TAR.ZST/TAR.GZ (Linux x64 e ARM64), APK Alpine Linux, wheel e sorgente Python. Nessuna pubblicazione su PyPI. I pacchetti non sono firmati; verificare SHA256SUMS. Vedere il README inglese.


**CAPTCHA e recupero:** le richieste di aggiunta, rimozione/DMCA e recupero richiedono una risposta dall’autore dell’issue. Tre errori chiudono e bloccano l’issue. Ogni tre tentativi di terzi il bot RadioDB limita l’account per 24 ore, 7 giorni, 1 mese, 6 mesi, 1 anno o permanentemente. Lo stato è cifrato nel branch moderation, in parti da 100 MB. Usare il [modulo di recupero](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=recovery.yml); i casi protetti, precedenti o di terzi richiedono l’approvazione del proprietario e la convalida dello stream.
