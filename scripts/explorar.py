"""Reconhecimento de tela: loga com um perfil, abre uma rota e mostra a estrutura da página.

    python explorar.py <perfil> <caminho> [--chamado G2MDS-1347]

Imprime o snapshot de acessibilidade (roles e nomes, base para os seletores
get_by_role/get_by_text) e salva um print em evidencias/<chamado>/explorar/.
Esses prints são de trabalho e não entram no PDF.
"""
import argparse
import re

from sgad import Sessao

ap = argparse.ArgumentParser()
ap.add_argument("perfil")
ap.add_argument("caminho")
ap.add_argument("--chamado", default="_explorar")
a = ap.parse_args()

with Sessao(a.chamado) as s:
    page = s.login(a.perfil)
    page.goto(s.url(a.caminho))
    page.wait_for_load_state("networkidle")
    pasta = s.dir / "explorar"
    pasta.mkdir(exist_ok=True)
    nome = re.sub(r"[^a-zA-Z0-9]+", "_", f"{a.perfil}_{a.caminho}").strip("_")
    page.screenshot(path=str(pasta / f"{nome}.png"), full_page=True)
    print(f"URL: {page.url}\nTítulo: {page.title()}\nPrint: {pasta / (nome + '.png')}\n")
    print(page.locator("body").aria_snapshot())
