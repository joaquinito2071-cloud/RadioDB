# RadioDB — Español

[English](../README.md) · [Français](README.fr.md) · [Português](README.pt.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

Directorio automático de emisoras de radio por Internet. Publica únicamente metadatos y enlaces públicos, nunca grabaciones. El repositorio es exclusivo del bot: las solicitudes de cambios (PR) se cierran automáticamente.

## Descargas y organización

Consulta la [rama data](https://github.com/joaquinito2071-cloud/RadioDB/tree/data) tras la primera ejecución. M3U, M3U8, JSON, XML, CSV, PLS y XSPF están disponibles también en GZIP. Las listas se organizan por países, categorías y fuentes; los grupos y categorías están en inglés. `all.m3u` agrupa por país, `all-by-category.m3u` por categoría principal, y `index.json` contiene el índice. Ejemplos: `countries/es.m3u`, `categories/children-family.m3u.gz`.

## Fuentes y solicitudes

Importa Radio Browser y explora TuneIn OPML incrementalmente con límite de consultas. Respeta las restricciones y utiliza TuneIn solo si cuentas con permiso para acceder y redistribuir sus datos. Los fallos HTTP (403, 429, 500, etc.), enlaces privados/caducados, páginas HTML y streams inaccesibles no se publican. No se garantiza disponibilidad desde todos los países ni cobertura total de TuneIn.

Solicita una emisora ausente de ambas fuentes mediante [el formulario de issues](https://github.com/joaquinito2071-cloud/RadioDB/issues/new/choose). Introduce nombre, URL pública autorizada y país. El bot comprueba duplicados y la disponibilidad; si falta una fuente, aplaza la solicitud. Nunca incluyas contraseñas.

## Administración

Crea el secreto `RADIODB_DB_PASSWORD` en Settings → Secrets and variables → Actions (contraseña aleatoria de 20+ caracteres). Las bases internas de radios manuales y de fuentes se guardan en archivos TAR.GZ cifrados con AES-256-GCM + scrypt, divididos en partes de hasta 100 MB con SHA-256. Los archivos cifrados son públicos, pero no la contraseña. No cambies la contraseña sin migrar los archivos.

Activa Actions y ejecuta [RadioDB update](https://github.com/joaquinito2071-cloud/RadioDB/actions/workflows/update.yml). El bot actualiza cada dos horas a los 17 minutos (UTC), sujeto a retrasos de GitHub. Solo la rama data se reemplaza; el código permanece en main. Consulta el [README inglés](../README.md) para todas las opciones, límites y recuperación de bases.
