# sgad-evidencias

Skill do [Claude Code](https://code.claude.com) que testa os critérios de aceite (CAs) de uma tarefa do **SGAD** (MPMG) num navegador real, tira prints de cada passo e gera o PDF de **Evidências de Teste** no modelo Hammer Consult. O PDF tem capa, folha de rosto, histórico, sumário, resumo, ambiente e uma página por CA.

O PDF é para a gestão do projeto: ele mostra o que está pronto e funcionando. Se algum CA for reprovado, **nenhum PDF é gerado**: o Claude relata o erro no chat, com o print da tela no momento da falha.

---

## Requisitos

| Item | Versão | Para quê |
|---|---|---|
| Claude Code | atual | executa a skill |
| Node.js | 22.20+ | `npx skills` (instalação) |
| Python | 3.9+ | testes (Playwright) e geração do PDF (PyMuPDF) |
| Google Chrome | opcional | navegador dos testes; sem ele, usa o Chromium do Playwright |
| poppler (`pdftoppm`) | opcional | o Claude confere o PDF gerado (`brew install poppler`) |

---

## 1. Instalação com `npx`

```bash
npx skills add gvillela7/sgad-evidencias -g -a claude-code
```

- `-g` instala para o seu usuário (vale em todos os projetos). Sem `-g`, instala só no projeto atual.
- `-a claude-code` instala só para o Claude Code.
- O repositório é privado? O comando é o mesmo, desde que o seu git tenha acesso ao GitHub.

A partir de uma cópia local (por exemplo, durante o desenvolvimento):

```bash
npx skills add ~/Projects/skills/sgad-evidencias -g -a claude-code
```

Para conferir se a skill foi instalada, abra o Claude Code e digite `/skills`: a `sgad-evidencias` deve aparecer na lista. Pelo terminal, use `npx skills list`.

### Atualizar e remover

```bash
npx skills check                     # há atualização?
npx skills update sgad-evidencias    # atualiza
npx skills remove sgad-evidencias    # remove
```

---

## 2. Setup: dependências e credenciais

Rode **uma vez por máquina**, no seu terminal. O script é interativo e pede senhas, então não peça ao Claude para rodá-lo:

```bash
bash ~/.claude/skills/sgad-evidencias/scripts/setup.sh
```

> O caminho acima é o padrão da instalação global. Se a skill estiver em outro lugar, confira com `npx skills list`.

Para instalar e configurar de uma vez:

```bash
npx skills add gvillela7/sgad-evidencias -g -a claude-code && bash ~/.claude/skills/sgad-evidencias/scripts/setup.sh
```

### O que o setup faz

1. **Python:** confere se a versão é 3.9 ou mais nova. Se `playwright` e `pymupdf` já estiverem instalados no Python do sistema, usa esse. Se não estiverem, cria um ambiente isolado em `~/.sgad/venv` e instala os dois ali (isso evita o bloqueio de `pip install` global do Python do Homebrew).
2. **Navegadores:** instala o Chromium do Playwright se ele faltar (é ele que gera o PDF) e avisa se o Google Chrome ou o `pdftoppm` não estiverem instalados.
3. **Configuração:** pergunta a URL do staging, seu nome e seu cargo (que aparecem em "Elaborado por" no PDF).
4. **Credenciais:** cadastra um perfil por vez (nome do perfil, login e senha). A senha é digitada sem aparecer na tela e pedida duas vezes para confirmar.

### Arquivos criados

| Arquivo | Conteúdo | Permissão |
|---|---|---|
| `~/.sgad/credenciais.json` | login e senha por perfil | `600` |
| `~/.sgad/config.json` | URL, autor, empresa, projeto, cliente | `600` |
| `~/.sgad/python` | caminho do Python que a skill usa | `600` |
| `~/.sgad/venv/` | ambiente Python isolado (só se foi preciso) | `700` |

`credenciais.json`:

```json
{
  "administrador": { "login": "usuario.admin", "senha": "..." },
  "auditor":       { "login": "usuario.auditor", "senha": "..." }
}
```

`config.json`:

```json
{
  "url": "https://sgad-staging.exemplo",
  "autor": { "nome": "Seu Nome", "cargo": "Analista de Requisitos" },
  "empresa": "Hammer Consult",
  "projeto": "(GI-19) SGAD",
  "cliente": "Ministério Público de Minas Gerais (MPMG)"
}
```

`empresa`, `projeto` e `cliente` são opcionais. Os valores acima são os usados quando eles não estão no arquivo.

---

## 3. Ajustar o setup

| Quero... | Como |
|---|---|
| Adicionar ou trocar a senha de um perfil | Rode o `setup.sh` de novo. Ele mostra os perfis atuais e acrescenta ou atualiza sem apagar os outros. |
| Remover um perfil | Edite `~/.sgad/credenciais.json` e apague a entrada. |
| Trocar a URL, o nome ou o cargo | Rode o `setup.sh` de novo (Enter mantém o valor atual) ou edite `~/.sgad/config.json`. |
| Mudar empresa, projeto ou cliente | Edite `~/.sgad/config.json`. |
| Reinstalar as dependências do zero | `rm -rf ~/.sgad/venv ~/.sgad/python` e rode o `setup.sh`. |

### Variáveis de ambiente (opcionais)

| Variável | Padrão | Efeito |
|---|---|---|
| `SGAD_URL` | valor do `config.json` | sobrepõe a URL |
| `SGAD_HEADLESS` | `0` | `1` roda sem abrir janela |
| `SGAD_SLOWMO` | `150` | pausa (ms) entre ações no navegador |
| `SGAD_CANAL` | `chrome` | vazio usa o Chromium em vez do Chrome |
| `SGAD_CREDENCIAIS` | `~/.sgad/credenciais.json` | outro arquivo de credenciais |
| `SGAD_PERMITIR_PRODUCAO` | — | `1` libera URLs que não parecem staging. **Evite.** |

---

## 4. Uso

Abra o Claude Code numa pasta de trabalho (é nela que ele cria `evidencias/`) e chame a skill com a tarefa e os CAs:

```text
/sgad-evidencias G2MDS-1347 — Garantir a unicidade do número do Empenho por exercício financeiro
Sprint 25 · Perfil: administrador
Tela: Adiantamentos > Lançamentos – Conta Bancária e Lançamentos – Cartão

CA01 — Impedir Empenho duplicado entre solicitações principais: ao informar um empenho já usado
por outra solicitação principal do mesmo exercício, o sistema deve impedir a gravação e exibir
"Já existe uma solicitação com este número de Empenho para o referido exercício financeiro."
CA02 — Validar independentemente do tipo de pagamento: a validação vale entre Conta Bancária e Cartão.
CA03 — Permitir o mesmo número em exercícios diferentes.
CA04 — Manter a propagação para complementações.
CA05 — Manter a propagação para suplementações.

Regra que não está na HU: o exercício é o ano de criação da solicitação.
```

Pedir em linguagem natural ("gera a evidência do G2MDS-1347 com estes CAs: ...") também funciona. O `/sgad-evidencias` só garante que a skill seja carregada.

### O que informar

- **Obrigatório:** o identificador `G2MDS-xxxx`, o título, os CAs com o texto completo e o perfil. O nome do perfil precisa ser igual ao cadastrado no setup.
- **Recomendado:** a tela ou rota da funcionalidade e os registros a usar (ex.: "use a solicitação 2026.12_01.1.3.1"). Sem isso, o Claude precisa procurar dados no sistema.
- **Se houver:** regras combinadas fora da HU, com a origem delas.

### O que acontece

1. O Claude mostra um plano curto, um item por CA.
2. Abre o Chrome, faz login com o perfil e registra o estado dos dados antes do teste.
3. Executa cada CA, confere o resultado na tela e tira os prints.
4. **Antes de qualquer ação irreversível** no staging (ex.: informar um empenho), ele para e pede sua confirmação.
5. Se todos os CAs forem aprovados ou não executados (com justificativa), ele gera o PDF. Se algum for reprovado, não gera nada e mostra o erro.

### Resultado

```text
evidencias/G2MDS-1347/
├── Evidencias-G2MDS-1347.pdf   ← entregável
├── evidencias.json             ← conteúdo do PDF (editável)
├── teste.py                    ← script do teste
├── execucao.jsonl              ← log da execução (sem senhas)
├── prints/                     ← figuras do PDF
└── downloads/                  ← arquivos baixados durante o teste
```

Para gerar o PDF de novo sem repetir o teste (por exemplo, depois de corrigir um texto em `evidencias.json`):

```bash
PY="$(cat ~/.sgad/python)"
"$PY" ~/.claude/skills/sgad-evidencias/scripts/gerar_pdf.py evidencias/G2MDS-1347/evidencias.json
```

**Nova versão do documento:** peça ao Claude para atualizar a evidência. Ele sobe a versão (1.0 → 1.1) e acrescenta uma linha no histórico de alterações.

---

## Estrutura do repositório

```text
SKILL.md                        instruções que o Claude segue
scripts/setup.sh                setup interativo (dependências, config, credenciais)
scripts/sgad.py                 login por perfil, prints, downloads
scripts/explorar.py             reconhecimento de telas (seletores)
scripts/gerar_pdf.py            gera e valida o PDF
references/formato-evidencias.md  schema do evidencias.json e estilo de escrita
references/exemplo-G2MDS-1347.pdf modelo de PDF (anonimizado, prints ocultos)
assets/                         capa, cabeçalho e fonte Inter (OFL)
```

## Segurança

- As senhas ficam **apenas** em `~/.sgad/credenciais.json`, fora do repositório e com permissão `600`. O `.gitignore` bloqueia o arquivo caso ele seja copiado para cá por engano.
- A skill recusa URLs que não parecem staging ou homologação.
- O PDF de exemplo foi anonimizado: logins, nomes e o host interno foram trocados no texto e nos metadados, e todos os prints foram substituídos por versões ilegíveis ("Print ocultado"). Ele serve só como modelo de layout.

## Solução de problemas

| Sintoma | Causa provável e solução |
|---|---|
| `Tela de login não encontrada` | A tela de login mudou. Ajuste os seletores em `login()` no `scripts/sgad.py`. |
| `Login do perfil 'x' não concluiu` | A senha está errada ou expirou. Rode o `setup.sh` e atualize o perfil. |
| `Perfil 'x' não existe` | Cadastre o perfil com o `setup.sh`. |
| `falha ao baixar o Chromium` | É um problema de rede ou proxy. Rode `"$(cat ~/.sgad/python)" -m playwright install chromium`. |
| `PDF NÃO GERADO` | Leia a lista de problemas: CA reprovado, figura ausente, identificador fora do formato `G2MDS-1234` ou autor sem nome (rode o `setup.sh`). |
| `externally-managed-environment` | O setup já contorna isso com `~/.sgad/venv`. Rode o `setup.sh` em vez de `pip install`. |

