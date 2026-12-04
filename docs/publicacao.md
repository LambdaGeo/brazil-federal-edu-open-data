# Publicação após o aceite

Passos para tornar o repositório público e gerar o DOI quando o artigo for aceito.

1. **Validação temática concluída**: planilhas importadas, `avaliar` executado e os arquivos de `dados/` e
   `resultados/` da validação versionados.
2. **Renomear o repositório** (sugestão: `brazil-federal-edu-open-data`) em Settings → General. O GitHub
   redireciona o nome antigo, mas o link no artigo deve usar o novo.
3. **Atualizar `CITATION.cff` e o README**: conferir autores, acrescentar `repository-code` com o endereço do
   repositório já com o nome novo, `version`, `date-released` e, em `preferred-citation`, a referência do artigo
   (revista, volume, número, páginas, DOI).
4. **Tornar público** em Settings → General → Danger Zone → Change visibility.
5. **Ligar o Zenodo ao GitHub**: em zenodo.org, entrar com a conta do GitHub, abrir GitHub nas configurações da
   conta e ativar o repositório. O Zenodo lê os metadados do `CITATION.cff`.
6. **Criar o release** no GitHub (por exemplo, `v1.0.0`, "Versão do artigo publicado na REMUNOM"). O Zenodo
   arquiva o release e gera dois DOIs: um da versão e um "concept DOI" que sempre aponta para a mais recente.
7. **Registrar o DOI**: badge do Zenodo e DOI no README e no `CITATION.cff` (campo `doi`); usar o DOI da versão
   no artigo, na prova final ou na versão de autor.
