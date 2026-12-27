# RadioDB — Deutsch

[English](../README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Português](README.pt.md) · [Italiano](README.it.md)

Automatisches Verzeichnis öffentlicher Internetradios. RadioDB veröffentlicht Metadaten und Links, keine Audioaufnahmen. Pull Requests werden automatisch geschlossen; nur der Bot erzeugt die Daten.

## Downloads

Der [data-Zweig](https://github.com/joaquinito2071-cloud/RadioDB/tree/data) enthält M3U, M3U8, JSON, XML, CSV, PLS und XSPF sowie GZIP-Versionen, nach Ländern, Kategorien und Quellen auf Englisch geordnet. Siehe `index.json`, etwa `countries/de.m3u`.

## Quellen und Vorschläge

Radio Browser und TuneIn OPML (schrittweise, beschränkte Suche). TuneIn nur bei erlaubtem Zugriff und erlaubter Weitergabe nutzen. HTTP-Fehler, HTML-Seiten, private und ablaufende URLs werden ausgeschlossen. Verfügbarkeit und Abdeckung können variieren.

Fehlende Sender lassen sich per [Issue](https://github.com/joaquinito2071-cloud/RadioDB/issues/new/choose) mit Name, öffentlicher autorisierter Stream-URL und Land vorschlagen. Der Bot prüft Duplikate und Erreichbarkeit. Bei einer nicht verfügbaren Quelle bleibt die Anfrage offen. Keine Passwörter veröffentlichen.

## Verwaltung

Actions-Secret `RADIODB_DB_PASSWORD` mit mindestens 20 zufälligen Zeichen erstellen. Die Datenbanken werden als GnuPG-AES-256-verschlüsselte TAR.GZ-Archive mit Teilen bis 100 MB und SHA-256-Prüfsummen gespeichert. Verschlüsselte Dateien sind öffentlich, das Passwort nicht. Secret nicht ohne Migration der Archive ändern.

Actions aktivieren und [RadioDB update](https://github.com/joaquinito2071-cloud/RadioDB/actions/workflows/update.yml) starten. Geplante Aktualisierung alle zwei Stunden zur Minute 17 UTC; Verzögerungen sind möglich. Details und Wiederherstellung im [englischen README](../README.md).

## Weiterleitungen und Entfernung

HTTP-Weiterleitungen 301, 302, 303, 307 und 308 werden bis zu fünf Schritte verfolgt, sofern der endgültige Stream gültig ist. Andere Issues als Sender- oder Entfernungsanfragen werden geschlossen. Das [Entfernungsformular](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=removal.yml) dient administrativer Entfernung (Urheberrecht, Senderanfrage oder anderer legitimer Grund), nicht einer rechtlichen Entscheidung. URL und bekannte Aliase werden gesperrt; ein ganzer Sender nur bei passender URL, Name und Land. Die verschlüsselte Blacklist `internal/blacklist.tar.gz.enc` nutzt dasselbe Secret und Teile bis 100 MB.

Alle TuneIn-OPML-Abfragen (Navigation, Auflösung und Suche) enthalten `format=all`.

Abgelehnte Pull Requests und Issues werden geschlossen und gesperrt (Grund: gelöst). Angenommene Anfragen werden ohne Sperre geschlossen. Berechtigte Moderatoren können Gespräche entsperren.

Der Moderationsworkflow prüft offene PRs alle fünf Minuten (oder manuell), ohne `pull_request_target`, Beitragscode oder Secrets. GitHub kann die Ausführung verzögern.

**Große Dateien:** Alle normalen und GZIP-Formate werden unabhängig oberhalb von 100 MB (100.000.000 Bytes) in nummerierte Teile mit SHA-256-Manifest `.manifest.json` aufgeteilt. Kleinere Dateien behalten ihren Namen. Alle Teile und das Manifest herunterladen und `python -m radiodb.parts join all.json.manifest.json` ausführen. Die Teile sind keine eigenständigen Dokumente. Siehe `split_files` im Index.

**DMCA-Berichte:** Für jede akzeptierte Copyright-/DMCA-Anfrage erstellt Python einen englischen Markdown-Bericht in [dmca/](../dmca/) im main-Branch mit einem Link zum ursprünglichen Issue. Die Veröffentlichung erfolgt nach der Entfernung und vor dem Schließen des Issues, ohne ChatGPT oder API-Schlüssel. Gesperrte URLs und private Daten werden nicht wiedergegeben. Der Bericht ist keine rechtliche Entscheidung.

**RadioDB-Pakete:** Nur Änderungen an `.py`-Dateien unter `radiodb/` im main-Branch lösen Builds aus. [GitHub Releases](https://github.com/joaquinito2071-cloud/RadioDB/releases) enthält EXE/ZIP (Windows), DEB/RPM/PKG.TAR.ZST/TAR.GZ (Linux x64 und ARM64), APK für Alpine Linux, Python-Wheel und Quellarchiv. Keine Veröffentlichung auf PyPI. Die Pakete sind unsigniert; SHA256SUMS prüfen. Siehe englisches README.


**CAPTCHA und Wiederherstellung:** Anfragen zur Aufnahme, Entfernung/DMCA und Wiederherstellung erfordern eine Antwort vom Issue-Autor. Drei falsche Antworten schließen und sperren das Issue. Je drei Versuche Dritter führen zu einer RadioDB-Bot-Sperre von 24 Stunden, 7 Tagen, 1 Monat, 6 Monaten, 1 Jahr oder dauerhaft. Der Status liegt verschlüsselt im moderation-Branch, in 100-MB-Teilen. Das [Wiederherstellungsformular](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=recovery.yml) verwenden; geschützte, alte oder fremde Fälle benötigen die Zustimmung des Eigentümers und eine Stream-Prüfung.
