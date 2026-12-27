# RadioDB — Português

[English](../README.md) · [Español](README.es.md) · [Français](README.fr.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

Diretório automatizado de rádios públicas na Internet. Publica metadados e ligações, não gravações. Pull requests são encerrados automaticamente: apenas o bot gera os dados.

## Downloads

A [branch data](https://github.com/joaquinito2071-cloud/RadioDB/tree/data) disponibiliza M3U, M3U8, JSON, XML, CSV, PLS e XSPF e versões GZIP, organizadas por país, categoria e fonte em inglês. Consulte `index.json`. Exemplo: `countries/pt.m3u`, `categories/news.json.gz`.

## Fontes e sugestões

Radio Browser e TuneIn OPML (exploração incremental e limitada). Utilize TuneIn apenas com autorização de acesso e redistribuição. Erros HTTP, páginas HTML, endereços privados e URLs expirados são excluídos. A disponibilidade depende do momento e do país; a cobertura do TuneIn não é garantida.

Para sugerir uma rádio ausente das duas fontes, [abra um issue](https://github.com/joaquinito2071-cloud/RadioDB/issues/new/choose) com nome, endereço público autorizado e país. O bot verifica duplicados e a disponibilidade. Se uma fonte estiver indisponível, a sugestão espera. Não partilhe palavras-passe.

## Administração

Crie o segredo de Actions `RADIODB_DB_PASSWORD` com uma palavra-passe aleatória de pelo menos 20 caracteres. As bases manual e de fornecedores são TAR.GZ cifradas com AES-256-GCM + scrypt, divididas em partes de até 100 MB com SHA-256. Os ficheiros cifrados são públicos, mas a palavra-passe é privada. Não altere o segredo sem migrar os arquivos.

Ative Actions e execute [RadioDB update](https://github.com/joaquinito2071-cloud/RadioDB/actions/workflows/update.yml). A execução está prevista de duas em duas horas, ao minuto 17 UTC, sujeita a atrasos do GitHub. Consulte o [README inglês](../README.md) para opções e recuperação.

## Redirecionamentos e remoções

Os redirecionamentos HTTP 301, 302, 303, 307 e 308 são seguidos até cinco saltos, desde que o áudio final seja válido. Issues que não sejam pedidos de inclusão ou remoção são encerrados. Use o [formulário de remoção](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=removal.yml) para remoção administrativa (direitos de autor, emissora ou outro motivo legítimo), não uma decisão jurídica. O URL e os aliases conhecidos são bloqueados; remover toda a rádio exige correspondência de URL, nome e país. A lista negra cifrada `internal/blacklist.tar.gz.enc` usa o mesmo segredo e partes de até 100 MB.

Todas as consultas OPML do TuneIn (navegação, resolução e pesquisa) incluem `format=all`.

Os pull requests e issues rejeitados são encerrados e bloqueados (motivo resolvido). Os pedidos aceites são encerrados sem bloqueio; moderadores autorizados podem desbloquear conversas.

O workflow de moderação verifica PR abertas a cada cinco minutos (ou manualmente), sem `pull_request_target`, código de contribuições ou segredos. O GitHub pode atrasar a execução.

**Ficheiros grandes:** todos os formatos normais e GZIP são divididos independentemente acima de 100 MB (100.000.000 bytes), em partes numeradas e com um manifesto `.manifest.json` SHA-256. Os ficheiros menores mantêm o nome. Descarregue todas as partes e o manifesto e execute `python -m radiodb.parts join all.json.manifest.json`. As partes não são documentos independentes. Consulte `split_files` no índice.

**Relatórios DMCA:** para cada pedido Copyright / DMCA aceite, Python gera um relatório Markdown em inglês em [dmca/](../dmca/) no ramo main, com ligação ao issue original. É publicado após a remoção e antes de fechar o issue, sem ChatGPT nem chaves de API. Não reproduz URLs bloqueados nem dados privados. Não constitui uma decisão jurídica.

**Pacotes RadioDB:** a compilação ocorre apenas quando muda código `.py` em `radiodb/` no ramo main. [GitHub Releases](https://github.com/joaquinito2071-cloud/RadioDB/releases) inclui EXE/ZIP (Windows), DEB/RPM/PKG.TAR.ZST/TAR.GZ (Linux x64 e ARM64), APK Alpine Linux, wheel e código fonte Python. Não há publicação no PyPI. Os pacotes não são assinados; verifique SHA256SUMS. Consulte o README inglês.


**CAPTCHA e recuperação:** os pedidos de inclusão, retirada/DMCA e recuperação exigem uma resposta do autor do issue. Três erros encerram e bloqueiam o issue. A cada três tentativas de terceiros, o bot RadioDB restringe a conta por 24 h, 7 dias, 1 mês, 6 meses, 1 ano ou permanentemente. O estado é cifrado no ramo moderation, em partes de 100 MB. Use o [formulário de recuperação](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=recovery.yml); casos protegidos, antigos ou de terceiros exigem aprovação do proprietário e validação do stream.
