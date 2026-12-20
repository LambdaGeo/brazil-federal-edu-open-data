# Publicação após o aceite

Passos para tornar o repositório público e gerar o DOI quando o artigo for aceito.

Situação em 20/12/2026: os passos 1 a 4 estão concluídos; o artigo foi publicado em 18/12/2026 (DOI 10.66104/n1rrqz66) e o
release v1.0.1 foi criado (a v1.0.0 falhou no Zenodo por causa do campo de licença do CITATION.cff e foi substituída). O Zenodo foi ligado e arquivou a v1.0.1 (DOI 10.5281/zenodo.23240318), já registrado no README e no `CITATION.cff`.

1. **Validação temática concluída**: planilhas importadas, `avaliar` executado e os arquivos de `dados/` e
   `resultados/` da validação versionados.
2. **Renomear o repositório** para `brazil-federal-edu-open-data`, na organização LambdaGeo, em Settings → General. O GitHub
   redireciona o nome antigo, mas o link no artigo deve usar o novo.
3. **Atualizar `CITATION.cff` e o README**: conferir autores, acrescentar `version`, `date-released` e, em `preferred-citation`, a referência do artigo
   (revista, volume, número, páginas, DOI).
4. **Tornar público** em Settings → General → Danger Zone → Change visibility.
5. **Ligar o Zenodo ao GitHub**: em zenodo.org, entrar com a conta do GitHub, abrir GitHub nas configurações da
   conta e ativar o repositório. O Zenodo lê os metadados do `CITATION.cff`.
6. **Criar o release** no GitHub (por exemplo, `v1.0.0`, "Versão do artigo publicado na REMUNOM"). O Zenodo
   arquiva o release e gera dois DOIs: um da versão e um "concept DOI" que sempre aponta para a mais recente.
7. **Registrar o DOI**: badge do Zenodo e DOI no README e no `CITATION.cff` (campo `doi`); usar o DOI da versão
   no artigo, na prova final ou na versão de autor.
