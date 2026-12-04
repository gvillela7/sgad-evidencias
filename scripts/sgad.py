"""Helpers para testar o SGAD com Playwright e capturar evidências.

Uso típico num script de teste:

    from sgad import Sessao

    with Sessao("G2MDS-1347") as s:
        page = s.login("administrador")          # perfil definido em SGAD_CREDENCIAIS
        page.goto(s.url("/prestacao-de-contas"))
        s.capturar(page, "adm-listagem", destacar=page.get_by_role("button", name="Exportar"))
        with page.expect_download() as d:
            page.get_by_role("button", name="Exportar").click()
        csv = s.salvar_download(d.value)
        s.capturar_csv(csv, "adm-csv")

Credenciais: NUNCA no código. Ficam num JSON fora do repositório, apontado por
SGAD_CREDENCIAIS (padrão: ~/.sgad/credenciais.json):

    {"administrador": {"login": "fabrica.administrador", "senha": "..."},
     "auditor":       {"login": "fabrica.auditoria",     "senha": "..."}}
"""
from __future__ import annotations

import csv
import html
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

from playwright.sync_api import Browser, BrowserContext, Download, Locator, Page, sync_playwright

def _url_config() -> str:
    try:
        return json.loads(Path("~/.sgad/config.json").expanduser().read_text()).get("url", "")
    except Exception:
        return ""


URL_BASE = (os.environ.get("SGAD_URL") or _url_config() or "https://sgad-staging.mpmg.mp.br").rstrip("/")
ARQ_CREDENCIAIS = Path(os.environ.get("SGAD_CREDENCIAIS", "~/.sgad/credenciais.json")).expanduser()
HEADLESS = os.environ.get("SGAD_HEADLESS", "0") == "1"
CANAL = os.environ.get("SGAD_CANAL", "chrome")  # "chrome" = Google Chrome instalado; "" = Chromium do Playwright
DESTAQUE_CSS = "outline: 3px solid #e00 !important; outline-offset: 2px !important;"


class ErroTeste(RuntimeError):
    """Falha que deve abortar o teste sem gerar PDF."""


def _verificar_ambiente() -> None:
    host = urlparse(URL_BASE).hostname or ""
    if not any(t in host for t in ("staging", "homolog", "hml", "dev", "localhost")):
        if os.environ.get("SGAD_PERMITIR_PRODUCAO") != "1":
            raise ErroTeste(
                f"SGAD_URL aponta para '{host}', que não parece staging/homologação. "
                "Recusando rodar. Defina SGAD_PERMITIR_PRODUCAO=1 só se for intencional."
            )


def _credenciais(perfil: str) -> dict:
    if not ARQ_CREDENCIAIS.exists():
        raise ErroTeste(f"Arquivo de credenciais não encontrado: {ARQ_CREDENCIAIS}")
    dados = json.loads(ARQ_CREDENCIAIS.read_text(encoding="utf-8"))
    if perfil not in dados:
        raise ErroTeste(f"Perfil '{perfil}' não existe em {ARQ_CREDENCIAIS}. Disponíveis: {', '.join(dados)}")
    c = dados[perfil]
    if not c.get("login") or not c.get("senha"):
        raise ErroTeste(f"Perfil '{perfil}' sem 'login' ou 'senha' em {ARQ_CREDENCIAIS}")
    return c


class Sessao:
    """Abre o navegador, faz login por perfil e grava prints em evidencias/<chamado>/prints."""

    def __init__(self, chamado: str, pasta: str | Path | None = None):
        _verificar_ambiente()
        self.chamado = chamado
        self.dir = Path(pasta or f"evidencias/{chamado}").resolve()
        self.dir_prints = self.dir / "prints"
        self.dir_downloads = self.dir / "downloads"
        self.dir_prints.mkdir(parents=True, exist_ok=True)
        self.dir_downloads.mkdir(parents=True, exist_ok=True)
        self.log = self.dir / "execucao.jsonl"
        self._pw = None
        self.browser: Browser | None = None
        self.contextos: dict[str, BrowserContext] = {}

    # ---------- ciclo de vida ----------
    def __enter__(self) -> "Sessao":
        self._pw = sync_playwright().start()
        kw = {"headless": HEADLESS, "slow_mo": int(os.environ.get("SGAD_SLOWMO", "150"))}
        try:
            self.browser = self._pw.chromium.launch(channel=CANAL or None, **kw)
        except Exception:
            self.browser = self._pw.chromium.launch(**kw)  # sem Chrome instalado: Chromium
        self._registrar("inicio", navegador=self.browser.browser_type.name, versao=self.browser.version)
        return self

    def __exit__(self, tipo, erro, tb):
        if erro is not None:
            # Print do estado da tela no momento da falha (fica só em disco, não vai pro PDF)
            for perfil, ctx in self.contextos.items():
                for i, p in enumerate(ctx.pages):
                    try:
                        p.screenshot(path=str(self.dir / f"FALHA-{perfil}-{i}.png"), full_page=True)
                    except Exception:
                        pass
            self._registrar("falha", erro=f"{tipo.__name__}: {erro}")
        else:
            self._registrar("fim")
        for ctx in self.contextos.values():
            ctx.close()
        if self.browser:
            self.browser.close()
        if self._pw:
            self._pw.stop()
        return False

    # ---------- utilitários ----------
    def url(self, caminho: str = "/") -> str:
        return urljoin(URL_BASE + "/", caminho.lstrip("/"))

    def _registrar(self, evento: str, **dados) -> None:
        linha = {"ts": datetime.now().isoformat(timespec="seconds"), "evento": evento, **dados}
        with self.log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False) + "\n")

    # ---------- login ----------
    def login(self, perfil: str, caminho_inicial: str = "/") -> Page:
        """Login com email/usuário + senha. Um contexto isolado por perfil (cookies separados)."""
        cred = _credenciais(perfil)
        ctx = self.browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True, locale="pt-BR")
        self.contextos[perfil] = ctx
        page = ctx.new_page()
        page.goto(self.url(caminho_inicial))
        page.wait_for_load_state("networkidle")

        campo_login = page.locator(
            "input[type=email], input[name*=email i], input[name*=login i], input[name*=user i], "
            "input[id*=email i], input[id*=login i], input[id*=user i]"
        ).first
        campo_senha = page.locator("input[type=password]").first
        try:
            campo_login.wait_for(state="visible", timeout=15000)
        except Exception as e:
            raise ErroTeste(f"Tela de login não encontrada em {page.url}. Ajuste os seletores em sgad.py.") from e
        campo_login.fill(cred["login"])
        campo_senha.fill(cred["senha"])
        page.locator("button[type=submit], input[type=submit]").first.click()
        try:
            page.wait_for_function(
                "() => !document.querySelector('input[type=password]')", timeout=20000
            )
        except Exception as e:
            raise ErroTeste(f"Login do perfil '{perfil}' não concluiu (senha errada ou tela mudou). URL: {page.url}") from e
        page.wait_for_load_state("networkidle")
        self._registrar("login", perfil=perfil, login=cred["login"])
        return page

    # ---------- evidências ----------
    def capturar(self, page: Page, id_print: str, destacar: Locator | list[Locator] | None = None,
                 pagina_inteira: bool = False) -> Path:
        """Salva prints/<id_print>.png. `destacar` contorna elementos em vermelho só durante o print."""
        alvos = destacar if isinstance(destacar, list) else ([destacar] if destacar else [])
        page.wait_for_load_state("networkidle")
        for loc in alvos:
            loc.first.evaluate("(el, css) => { el.dataset.sgadOld = el.style.cssText; el.style.cssText += css; }", DESTAQUE_CSS)
        destino = self.dir_prints / f"{id_print}.png"
        page.screenshot(path=str(destino), full_page=pagina_inteira)
        for loc in alvos:
            loc.first.evaluate("el => { el.style.cssText = el.dataset.sgadOld || ''; delete el.dataset.sgadOld; }")
        self._registrar("print", id=id_print, url=page.url)
        return destino

    def salvar_download(self, download: Download) -> Path:
        destino = self.dir_downloads / download.suggested_filename
        download.save_as(str(destino))
        self._registrar("download", arquivo=destino.name)
        return destino

    def capturar_csv(self, caminho: Path, id_print: str, sep: str | None = None) -> Path:
        """Renderiza o CSV baixado como tabela (nome do arquivo + todas as linhas) e tira print."""
        bruto = caminho.read_bytes()
        try:
            texto, cod = bruto.decode("utf-8-sig"), "UTF-8"
        except UnicodeDecodeError:
            texto, cod = bruto.decode("latin-1"), "Latin-1"
        sep = sep or csv.Sniffer().sniff(texto.splitlines()[0] if texto else ",", delimiters=";,\t").delimiter
        linhas = list(csv.reader(texto.splitlines(), delimiter=sep))
        cab, corpo = (linhas[0], linhas[1:]) if linhas else ([], [])
        th = "".join(f"<th>{html.escape(c)}</th>" for c in cab)
        trs = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in l) + "</tr>" for l in corpo)
        doc = f"""<html><head><meta charset="utf-8"><style>
          body{{font:12px Inter,Arial,sans-serif;margin:16px;color:#222}}
          h1{{font-size:14px;margin:0 0 4px}} p{{margin:0 0 10px;color:#666}}
          table{{border-collapse:collapse}} th,td{{border:1px solid #ccc;padding:3px 6px;white-space:nowrap}}
          th{{background:#f0f0f0}}</style></head><body>
          <h1>{html.escape(caminho.name)}</h1>
          <p>{cod} · separador "{html.escape(sep)}" · {len(cab)} colunas · {len(corpo)} linhas</p>
          <table><tr>{th}</tr>{trs}</table></body></html>"""
        ctx = self.browser.new_context(viewport={"width": 1440, "height": 400})
        p = ctx.new_page()
        p.set_content(doc)
        largura = p.evaluate("document.documentElement.scrollWidth")
        p.set_viewport_size({"width": min(max(largura + 32, 800), 4000), "height": 400})
        destino = self.dir_prints / f"{id_print}.png"
        p.screenshot(path=str(destino), full_page=True)
        ctx.close()
        self._registrar("print", id=id_print, arquivo=caminho.name, colunas=len(cab), linhas=len(corpo))
        return destino


def falhar(mensagem: str) -> None:
    """Use quando um CA for reprovado: aborta o teste sem gerar PDF."""
    raise ErroTeste(mensagem)


if __name__ == "__main__":
    print(__doc__)
    sys.exit(0)
