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

## Redirecciones, moderación y retiradas

Se siguen las redirecciones HTTP 301, 302, 303, 307 y 308 (hasta cinco saltos); solo se admite el destino final válido de audio. Los destinos privados, los bucles y los errores se rechazan.

Los issues ajenos a solicitudes de alta de emisoras manuales o de retirada se cierran automáticamente. Para retirar una entrada por copyright/DMCA, solicitud del titular u otro motivo legítimo, utiliza el [formulario de retirada](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=removal.yml). Es una retirada administrativa del catálogo, no una resolución jurídica. El bot bloquea la URL exacta y sus redirecciones conocidas; solo amplía la retirada a toda la emisora si coinciden URL, nombre y país. Después de una retirada válida se solicita una actualización específica, que puede esperar a que finalice otra ejecución. La blacklist se conserva cifrada como `internal/blacklist.tar.gz.enc`, en partes de hasta 100 MB, con el mismo secreto privado. La base anterior se migra automáticamente.

Las consultas OPML de TuneIn (navegación, resolución y búsqueda) incluyen siempre `format=all`.

Los PR y los issues rechazados se cierran y bloquean (motivo resuelto). Las solicitudes aceptadas se cierran normalmente, sin bloqueo. Los moderadores autorizados pueden desbloquear conversaciones.

El workflow de moderación de PR revisa las solicitudes abiertas cada cinco minutos y se puede ejecutar manualmente. No necesita permitir `pull_request_target` ni acceder a código de contribuciones o secretos; GitHub puede retrasar la ejecución.

**Archivos grandes:** todos los formatos normales y GZIP se dividen independientemente al superar 100 MB (100.000.000 bytes). Las partes numeradas, por ejemplo `all.json.part0001` o `all.json.gz.part0001`, se acompañan de un manifiesto `.manifest.json` con SHA-256. Los archivos más pequeños conservan sus nombres. Descarga todas las partes y el manifiesto y ejecuta `python -m radiodb.parts join all.json.manifest.json` para reconstruir el original; no son documentos independientes. Consulta el índice `split_files`.

**Informes DMCA:** para cada solicitud aceptada de Copyright / DMCA, Python genera un informe Markdown en inglés en [dmca/](../dmca/) de la rama main, vinculado al issue original. Se publica después de guardar la retirada y antes de cerrar el issue, sin ChatGPT ni claves API. No reproduce URLs bloqueadas ni datos privados. No es una resolución jurídica.

**Paquetes de RadioDB:** se compilan únicamente cuando cambia código `.py` de `radiodb/` en main. [GitHub Releases](https://github.com/joaquinito2071-cloud/RadioDB/releases) recibe EXE/ZIP (Windows), DEB/RPM/PKG.TAR.ZST/TAR.GZ (Linux x64 y ARM64), APK real de Alpine Linux, además del wheel y paquete fuente Python. No se publica en PyPI. Los instaladores no están firmados; comprueba SHA256SUMS. Consulta las instrucciones del README inglés.


**CAPTCHA y recuperación:** las altas, retiradas/DMCA y recuperaciones requieren responder al reto de texto desde la cuenta autora del issue. Tres respuestas incorrectas cierran y bloquean la solicitud. Cada tres intentos de terceros, el bot restringe la cuenta por 24 h, 7 días, 1 mes, 6 meses, 1 año o permanentemente, según reincidencia. Es un bloqueo de RadioDB, no de toda GitHub. El estado se cifra en la rama moderation (archivos captcha.tar.gz.enc y user-blocks.tar.gz.enc, partes de hasta 100 MB). Para recuperar una radio utiliza [el formulario](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=recovery.yml). Las retiradas protegidas, antiguas o de otro usuario requieren aprobación del propietario y el enlace debe pasar validación.
