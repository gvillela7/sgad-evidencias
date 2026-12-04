---
name: sgad-evidencias
description: Executa testes de critérios de aceite no sistema SGAD (MPMG) com navegador real, captura prints de cada passo e gera o PDF de Evidências de Teste no modelo Hammer Consult. Use quando pedirem para gerar evidência, testar com evidência, validar critérios de aceite (CA) ou montar o PDF de evidências de uma tarefa do SGAD identificada como G2MDS-xxxx.
---

# Evidências de Teste do SGAD

**Entrada** (no prompt): o identificador da tarefa (`<CHAMADO>`, no formato `G2MDS-xxxx`), o título da história, a sprint, os CAs e o perfil (ou perfis) a usar.
**Saída:** `evidencias/<CHAMADO>/Evidencias-<CHAMADO>.pdf`, no modelo de `references/exemplo-G2MDS-1347.pdf`: capa, folha de rosto, histórico, sumário, resumo, ambiente e dados usados, e uma página por CA.
**Público:** a gestão do projeto, que quer saber o que está pronto e funcionando. Escreva para ela: frases curtas, o fato observado e o resultado, sem detalhe de implementação.

## Regras que não se negociam

1. **Credenciais nunca no código, no log, no chat nem no PDF.** O login é feito por `scripts/sgad.py`, que lê `~/.sgad/credenciais.json`. O PDF pode citar o login do usuário de teste, nunca a senha.
2. **Só staging/homologação.** `sgad.py` recusa URLs que não parecem staging. Não use `SGAD_PERMITIR_PRODUCAO=1` sem pedido explícito do usuário.
3. **Falhou, não gera PDF.** Se um CA for reprovado ou a execução quebrar, pare. Não gere PDF, nem parcial. Reporte no chat: qual CA, o que foi feito, o resultado esperado e o obtido, a mensagem de erro e o print `evidencias/<CHAMADO>/FALHA-*.png` (abra com Read e descreva o que aparece nele).
4. **Nada inventado.** Cada afirmação de um CA descreve o que está visível numa figura ou num arquivo baixado. Mensagens do sistema vão entre aspas, exatamente como aparecem na tela. Se o CA não pôde ser testado, o status é `nao_executado`, com o motivo e o que seria preciso para testá-lo.
5. **Ações irreversíveis exigem confirmação.** Se um CA exigir uma ação que não pode ser desfeita no staging (ex.: informar empenho, que gera prestação de contas), descreva a ação e o efeito no chat e espere o usuário confirmar. Sem confirmação, o CA fica `nao_executado`, com o motivo.
6. **Divergência entre CA e regra:** se o sistema segue uma regra que contradiz o texto do CA, ou se você usou uma regra que não está escrita na HU, registre isso no texto do CA, com a origem da regra (como o CA03 do exemplo). Se o comportamento contraria o CA sem nenhuma regra que o justifique, o CA está reprovado (regra 3).

## Fluxo

### 0. Entender a entrada
Extraia do prompt o `<CHAMADO>` (ex.: `G2MDS-1347`), o título, a sprint, os CAs com ID e descrição e os perfis. Se faltar o identificador, os CAs ou o perfil, pergunte antes de abrir o navegador. Converta cada CA em passos concretos (tela, aba, campo, o que conferir) e mostre o plano em poucas linhas.

### 1. Pré-requisitos
O ambiente é preparado por `scripts/setup.sh`, que o **usuário** roda no próprio terminal. O script é interativo e pede senhas, então você não deve rodá-lo. Ele grava em `~/.sgad/python` o interpretador com Playwright e PyMuPDF, e em `~/.sgad/config.json` a URL e o autor (nome e cargo, para "Elaborado por"). Use sempre `PY="$(cat ~/.sgad/python)"` e rode os scripts com `"$PY"`, nunca com `python`.

Confira antes de começar:
```bash
test -f ~/.sgad/python && PY="$(cat ~/.sgad/python)" && "$PY" -c "import json,os;print(list(json.load(open(os.path.expanduser('~/.sgad/credenciais.json')))))"
```
Isso lista só os nomes dos perfis; nunca imprima as senhas. Se falhar, ou se faltar algum perfil do teste, pare e peça ao usuário para rodar `bash <skill>/scripts/setup.sh`, que acrescenta perfis sem apagar os existentes.

Variáveis opcionais: `SGAD_URL` (sobrepõe o config), `SGAD_HEADLESS=1` (sem janela; o padrão é navegador visível), `SGAD_SLOWMO` (ms entre ações, padrão 150), `SGAD_CANAL` (`chrome` usa o Google Chrome instalado).

### 2. Reconhecer as telas e os dados
Para cada tela ou perfil envolvido:
```bash
"$PY" <skill>/scripts/explorar.py <perfil> <rota> --chamado <CHAMADO>
```
Use o snapshot de acessibilidade impresso para escolher seletores (`get_by_role`, `get_by_text`, `get_by_label`); prefira-os a seletores CSS. Se o login falhar com "Tela de login não encontrada", ajuste `login()` no `sgad.py`.

Antes de mexer em qualquer dado, registre o estado inicial que o teste vai usar (quais registros, com quais valores) e capture prints disso. Esse estado vira a tabela e as figuras da seção "Ambiente, usuário e dados usados".

### 3. Escrever e rodar o teste
Crie `evidencias/<CHAMADO>/teste.py` usando `Sessao` (veja a docstring de `scripts/sgad.py`):
- `s.login(perfil)`: um contexto isolado por perfil.
- `s.capturar(page, "<id>")`: um print por momento que importa (antes da ação, durante a edição, resultado ou mensagem). `destacar=locator` contorna um elemento em vermelho; use só quando ajudar a ler o print.
- `s.salvar_download(...)` + `s.capturar_csv(caminho, "<id>")`: para arquivos exportados.
- Conferências de verdade: `assert` ou `falhar("CA0X: esperado ..., obtido ...")` sobre o texto exibido, o valor gravado ou a contagem de linhas. Tirar o print não basta.
- IDs de print: `ca01-edicao`, `ca01-mensagem`, `dados-conta-bancaria`. Cada ID é usado uma vez.

Rode com `cd evidencias/<CHAMADO> && "$PY" teste.py` (com `sys.path` apontando para `<skill>/scripts`). Se der exceção, aplique a regra 3.

### 4. Revisar os prints
Abra cada PNG de `prints/` com Read. Confirme que ele mostra o que o texto do CA afirma (o valor, a mensagem, o toast) e que nenhum modal ou loading cobre a informação. Refaça o que estiver ruim.

### 5. Montar o JSON e gerar o PDF
Escreva `evidencias/<CHAMADO>/evidencias.json` conforme `references/formato-evidencias.md` (schema e estilo de escrita). Pegue a data do teste de `execucao.jsonl` e a versão do SGAD da tela do sistema. Depois:
```bash
"$PY" <skill>/scripts/gerar_pdf.py evidencias/<CHAMADO>/evidencias.json
```
O script numera as figuras e o sumário sozinho, lê o autor do config e valida antes de gerar (CA reprovado, figura ausente, identificador fora do formato, autor vazio). Se ele recusar, corrija ou aplique a regra 3.

**Nova versão de uma evidência existente:** se `evidencias.json` já existir, incremente `versao` (1.0 → 1.1) e acrescente uma linha no topo de `historico` dizendo o que mudou.

### 6. Conferir e entregar
Converta as páginas 1, 2 e 4 e uma página de CA em imagem (`pdftoppm -r 60 -png`) e veja com Read. Entregue o caminho do PDF e o placar ("4 aprovados, 1 não executado").
