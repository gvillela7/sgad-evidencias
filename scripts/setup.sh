#!/usr/bin/env bash
# Setup da skill sgad-evidencias. Rode no SEU terminal (é interativo):
#   bash ~/.claude/skills/sgad-evidencias/scripts/setup.sh
#
# 1. Verifica Python 3.9+ e os pacotes playwright e pymupdf; se faltar, cria ~/.sgad/venv e instala.
# 2. Verifica o Chromium do Playwright (instala se faltar) e avisa sobre Chrome/pdftoppm.
# 3. Cria/atualiza ~/.sgad/config.json (URL, autor) e ~/.sgad/credenciais.json (perm. 600).
# Compatível com o bash 3.2 do macOS.
set -euo pipefail

DIR="$HOME/.sgad"
CRED="$DIR/credenciais.json"
CONF="$DIR/config.json"
VENV="$DIR/venv"
URL_PADRAO="https://sgad-staging.mpmg.mp.br"

ok()   { printf '  \033[32m✓\033[0m %s\n' "$1"; }
aviso(){ printf '  \033[33m!\033[0m %s\n' "$1"; }
erro() { printf '  \033[31m✗\033[0m %s\n' "$1"; exit 1; }
sim()  { local r; read -r -p "$1 [S/n] " r; case "$r" in [nN]*) return 1;; *) return 0;; esac; }

umask 077
mkdir -p "$DIR"; chmod 700 "$DIR"

echo "== 1. Python =="
command -v python3 >/dev/null || erro "python3 não encontrado. Instale (ex.: brew install python) e rode de novo."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' \
  || erro "Python 3.9+ necessário (encontrado: $(python3 -V 2>&1))."
ok "$(python3 -V 2>&1) em $(command -v python3)"

PY=""
PACOTES="playwright pymupdf"
CHECA='import playwright, pymupdf'
if python3 -c "$CHECA" 2>/dev/null; then
  PY="$(command -v python3)"
  ok "playwright e pymupdf já instalados no Python do sistema"
elif [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -c "$CHECA" 2>/dev/null; then
  PY="$VENV/bin/python"
  ok "playwright e pymupdf já instalados em $VENV"
else
  for p in $PACOTES; do python3 -c "import $p" 2>/dev/null && ok "$p presente no sistema" || aviso "pacote $p não encontrado"; done
  sim "Criar ambiente isolado em $VENV e instalar $PACOTES?" || erro "Sem esses pacotes a skill não funciona."
  [ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
  "$VENV/bin/python" -m pip install -q --upgrade pip
  "$VENV/bin/python" -m pip install -q $PACOTES
  PY="$VENV/bin/python"
  ok "instalado em $VENV: $("$PY" -c 'from importlib.metadata import version as v; print(", ".join(f"{p} {v(p)}" for p in ("playwright","pymupdf")))')"
fi
printf '%s\n' "$PY" > "$DIR/python"
ok "interpretador da skill gravado em $DIR/python"

echo "== 2. Navegadores e ferramentas =="
if "$PY" - <<'EOF' 2>/dev/null
import os, sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    sys.exit(0 if os.path.exists(p.chromium.executable_path) else 1)
EOF
then
  ok "Chromium do Playwright presente"
else
  aviso "Chromium do Playwright ausente (usado para gerar o PDF)"
  if "$PY" -m playwright install chromium; then
    ok "Chromium instalado"
  else
    aviso "falha ao baixar o Chromium. Sem ele o PDF não é gerado. Tente de novo com:"
    echo "      \"$PY\" -m playwright install chromium"
  fi
fi
if [ -d "/Applications/Google Chrome.app" ] || command -v google-chrome >/dev/null 2>&1; then
  ok "Google Chrome instalado (usado nos testes)"
else
  aviso "Google Chrome não encontrado: os testes vão usar o Chromium do Playwright"
fi
if command -v pdftoppm >/dev/null; then ok "pdftoppm presente"
else aviso "pdftoppm ausente (opcional, para conferir o PDF): brew install poppler"; fi

echo "== 3. Configuração =="
ler_conf() { "$PY" -c "import json,sys
try: d=json.load(open('$CONF'))
except Exception: d={}
for k in sys.argv[1].split('.'): d=d.get(k,{}) if isinstance(d,dict) else {}
print(d if isinstance(d,str) else '')" "$1"; }
URL_ATUAL="$(ler_conf url)"; NOME_ATUAL="$(ler_conf autor.nome)"; CARGO_ATUAL="$(ler_conf autor.cargo)"
read -r -p "  URL do SGAD (staging) [${URL_ATUAL:-$URL_PADRAO}]: " URL
read -r -p "  Seu nome, para 'Elaborado por' [${NOME_ATUAL}]: " NOME
read -r -p "  Seu cargo [${CARGO_ATUAL:-Analista de Requisitos}]: " CARGO
URL="${URL:-${URL_ATUAL:-$URL_PADRAO}}"; NOME="${NOME:-$NOME_ATUAL}"; CARGO="${CARGO:-${CARGO_ATUAL:-Analista de Requisitos}}"
[ -z "$NOME" ] && aviso "nome vazio: o PDF não será gerado até você preencher (rode o setup de novo)"
printf '%s\n%s\n%s\n' "$URL" "$NOME" "$CARGO" | "$PY" -c "
import json, sys
url, nome, cargo = (sys.stdin.readline().rstrip('\\n') for _ in range(3))
try: d = json.load(open('$CONF'))
except Exception: d = {}
d['url'] = url
d['autor'] = {'nome': nome, 'cargo': cargo}
json.dump(d, open('$CONF', 'w'), indent=2, ensure_ascii=False)
"
chmod 600 "$CONF"
ok "configuração gravada em $CONF"

echo "== 4. Credenciais =="
if [ -f "$CRED" ]; then
  ok "já existe $CRED com os perfis: $("$PY" -c "import json;print(', '.join(json.load(open('$CRED'))) or '(nenhum)')")"
  sim "Adicionar ou atualizar perfis?" || { chmod 600 "$CRED"; echo; echo "Pronto."; exit 0; }
else
  echo '{}' > "$CRED"
fi
chmod 600 "$CRED"

echo "  Nome do perfil em minúsculas, sem espaço (ex.: administrador, auditor, gestor-contabil)."
while :; do
  read -r -p "  Perfil (Enter para terminar): " PERFIL
  [ -z "$PERFIL" ] && break
  case "$PERFIL" in *[!a-z0-9_-]*) aviso "use só a-z, 0-9, - ou _"; continue;; esac
  read -r -p "  Login/e-mail de '$PERFIL': " LOGIN
  [ -z "$LOGIN" ] && { aviso "login vazio, perfil ignorado"; continue; }
  IFS= read -r -s -p "  Senha de '$PERFIL': " SENHA; echo
  IFS= read -r -s -p "  Repita a senha: " SENHA2; echo
  [ "$SENHA" != "$SENHA2" ] && { aviso "senhas diferentes, perfil ignorado"; continue; }
  [ -z "$SENHA" ] && { aviso "senha vazia, perfil ignorado"; continue; }
  # Senha via stdin (não aparece em argumentos de processo nem em variáveis exportadas)
  printf '%s\n%s\n%s\n' "$PERFIL" "$LOGIN" "$SENHA" | "$PY" -c "
import json, sys
perfil, login, senha = (sys.stdin.readline().rstrip('\n') for _ in range(3))
d = json.load(open('$CRED'))
d[perfil] = {'login': login, 'senha': senha}
json.dump(d, open('$CRED', 'w'), indent=2, ensure_ascii=False)
"
  unset SENHA SENHA2
  ok "perfil '$PERFIL' salvo"
done
chmod 600 "$CRED"
ok "perfis cadastrados: $("$PY" -c "import json;print(', '.join(json.load(open('$CRED'))) or '(nenhum)')")"
echo
echo "Pronto. As senhas ficam só em $CRED (permissão 600). Nunca coloque esse arquivo num repositório."
