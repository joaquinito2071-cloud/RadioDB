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
