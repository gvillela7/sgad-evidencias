"""Gera o PDF de Evidências de Teste (modelo Hammer Consult / SGAD).

    "$PY" gerar_pdf.py evidencias/<CHAMADO>/evidencias.json

Estrutura gerada: capa · folha de rosto · histórico de alterações · sumário ·
resumo · ambiente, usuário e dados usados · uma seção por CA (cada uma em página
nova). Cabeçalho com as marcas e rodapé "Página X de Y" em todas as páginas
menos a capa. Formato do JSON: references/formato-evidencias.md.

NÃO gera nada (sai com código 1 e lista os problemas) se:
  - algum CA estiver "reprovado";
  - uma figura referenciada não existir em prints/<id>.png;
  - faltar campo obrigatório ou o chamado não tiver o formato PROJETO-NÚMERO.
"""
from __future__ import annotations

import html
import json
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import pymupdf
from playwright.sync_api import sync_playwright

SKILL = Path(__file__).resolve().parent.parent
ASSETS = SKILL / "assets"
FONTES = ASSETS / "fonts"
CONFIG = Path("~/.sgad/config.json").expanduser()

AZUL, VERDE, TEXTO, CINZA, BORDA = "#033e6b", "#0fcf6e", "#1e2022", "#677788", "#c9d6e3"
STATUS = {"aprovado": "Aprovado", "nao_executado": "Não executado", "reprovado": "Reprovado"}
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]
e = html.escape


# ---------------------------------------------------------------- dados
def carregar(arq: Path) -> dict:
    d = json.loads(arq.read_text(encoding="utf-8"))
    try:
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        cfg = {}
    autor = d.get("autor") or cfg.get("autor") or {}
    d.setdefault("empresa", cfg.get("empresa", "Hammer Consult"))
    d.setdefault("projeto", cfg.get("projeto", "(GI-19) SGAD"))
    d.setdefault("cliente", cfg.get("cliente", "Ministério Público de Minas Gerais (MPMG)"))
    d["autor"] = autor
    d.setdefault("versao", "1.0")
    for ca in d.get("cas", []):
        if ca.get("status") == "nao_testavel":  # nome antigo
            ca["status"] = "nao_executado"
    if not d.get("historico") and d.get("cas") and autor.get("nome"):
        ids = [c["id"] for c in d["cas"]]
        faixa = ids[0] if len(ids) == 1 else f"{ids[0]} a {ids[-1]}"
        d["historico"] = [{"versao": d["versao"], "data": d.get("data", ""),
                           "descricao": f"Criação do documento com as evidências dos {faixa}.",
                           "autor": autor["nome"]}]
    return d


def validar(d: dict, base: Path) -> list[str]:
    erros = []
    for c in ("chamado", "titulo", "sprint", "data", "ambiente", "resumo", "cas"):
        if not d.get(c):
            erros.append(f"campo obrigatório ausente: {c}")
    if d.get("chamado") and not re.fullmatch(r"[A-Z][A-Z0-9]*-\d+", d["chamado"]):
        erros.append(f"chamado '{d['chamado']}' fora do formato PROJETO-NÚMERO (ex.: G2MDS-1347)")
    if not d["autor"].get("nome") or not d["autor"].get("cargo"):
        erros.append("autor sem nome/cargo: rode scripts/setup.sh ou informe 'autor' no JSON")
    if not re.fullmatch(r"\d{2}/\d{2}/\d{4}", d.get("data", "")):
        erros.append("data deve ser DD/MM/AAAA")
    amb = d.get("ambiente") or {}
    if not amb.get("url") or not amb.get("versao_sgad"):
        erros.append("ambiente precisa de 'url' e 'versao_sgad'")
    figs = [f["id"] for f in (d.get("ambiente_dados") or {}).get("figuras", [])]
    for ca in d.get("cas", []):
        st = ca.get("status")
        if st not in STATUS:
            erros.append(f"{ca.get('id')}: status inválido '{st}' (use aprovado ou nao_executado)")
        elif st == "reprovado":
            erros.append(f"{ca.get('id')} REPROVADO: {' '.join(ca.get('paragrafos', []))}")
        if not ca.get("paragrafos"):
            erros.append(f"{ca.get('id')}: 'paragrafos' vazio (descreva o que foi feito e o resultado)")
        if st == "aprovado" and not ca.get("figuras"):
            erros.append(f"{ca.get('id')}: CA aprovado sem nenhuma figura de evidência")
        figs += [f["id"] for f in ca.get("figuras", [])]
    for f in figs:
        if not (base / "prints" / f"{f}.png").exists():
            erros.append(f"figura inexistente: prints/{f}.png")
    dup = sorted({f for f in figs if figs.count(f) > 1})
    if dup:
        erros.append(f"figura usada mais de uma vez: {', '.join(dup)}")
    return erros


# ---------------------------------------------------------------- HTML
def css() -> str:
    f = FONTES.as_uri()
    return f"""
@font-face {{ font-family: InterDoc; src: url('{f}/Inter-Regular.otf'); font-weight: 400; }}
@font-face {{ font-family: InterDoc; src: url('{f}/Inter-Bold.otf'); font-weight: 700; }}
@font-face {{ font-family: InterDoc; src: url('{f}/Inter-Italic.otf'); font-style: italic; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: InterDoc, sans-serif; font-size: 10.5pt; line-height: 1.5; color: {TEXTO}; }}
.secao {{ page-break-before: always; }}
.secao:first-child {{ page-break-before: auto; }}
h1 {{ font-size: 15pt; font-weight: 700; color: {AZUL}; margin: 0 0 12pt; padding-bottom: 5pt;
      border-bottom: 1.2pt solid {VERDE}; line-height: 1.3; }}
p {{ margin: 0 0 8pt; }}
.sobre {{ color: {VERDE}; font-weight: 700; font-size: 12pt; margin-bottom: 2pt; }}
.id {{ color: {AZUL}; font-weight: 700; font-size: 28pt; line-height: 1.2; }}
.tit {{ color: {AZUL}; font-size: 16pt; line-height: 1.3; margin: 4pt 0 26pt; }}
table {{ border-collapse: collapse; width: 100%; margin: 4pt 0 12pt; }}
th {{ background: {AZUL}; color: #fff; font-weight: 700; text-align: left; }}
th, td {{ border: 0.75pt solid {BORDA}; padding: 4pt 6pt; vertical-align: top; }}
tr {{ page-break-inside: avoid; }}
.sum {{ display: flex; align-items: baseline; margin: 0 0 6pt; }}
.sum .t {{ flex: 0 1 auto; }}
.sum .pt {{ flex: 1 1 auto; border-bottom: 1pt dotted #8a97a5; margin: 0 4pt; transform: translateY(-3pt); min-width: 12pt; }}
.sum .n {{ flex: 0 0 auto; }}
figure {{ margin: 6pt 0 14pt; text-align: center; page-break-inside: avoid; }}
figure img {{ width: 92%; max-height: 118mm; object-fit: contain; border: 0.5pt solid #e5e9ee; }}
figcaption {{ font-style: italic; color: {CINZA}; font-size: 9.5pt; margin-top: 4pt; }}
"""


def tabela(colunas, linhas, larguras=None) -> str:
    cg = "<colgroup>" + "".join(f'<col style="width:{w}%">' for w in larguras) + "</colgroup>" if larguras else ""
    th = "".join(f"<th>{e(str(c))}</th>" for c in colunas)
    tr = "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in l) + "</tr>" for l in linhas)
    return f"<table>{cg}<thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>"


def paragrafos(v) -> str:
    v = v if isinstance(v, list) else ([v] if v else [])
    return "".join(f"<p>{e(x)}</p>" for x in v)


def titulos_sumario(d) -> list[str]:
    return ["Resumo", "Ambiente, usuário e dados usados"] + [
        f"{ca['id']} — {ca['descricao']} — {STATUS[ca['status']]}" for ca in d["cas"]]


def html_corpo(d: dict, base: Path, paginas: dict[str, int] | None) -> str:
    n = 0
    def figuras(lst):
        nonlocal n
        out = []
        for f in lst or []:
            n += 1
            src = (base / "prints" / f"{f['id']}.png").as_uri()
            out.append(f'<figure><img src="{src}"><figcaption>Figura {n} – {e(f["legenda"])}</figcaption></figure>')
        return "".join(out)

    a = d["autor"]
    amb = d["ambiente"]
    rosto = [["Documento", "Evidências de Teste"],
             ["História", f"{d['chamado']} — {d['titulo']}"],
             ["Projeto", d["projeto"]], ["Cliente", d["cliente"]], ["Sprint", d["sprint"]],
             ["Ambiente", f"{amb.get('nome', 'Staging')} ({amb['url']}), SGAD {amb['versao_sgad']}"],
             ["Elaborado por", f"{a['nome']} — {a['cargo']}, {d['empresa']}"],
             ["Versão", d["versao"]], ["Data", d["data"]]]
    hist = [[h["versao"], h["data"], h["descricao"], h["autor"]] for h in d["historico"]]
    sumario = "".join(
        f'<div class="sum"><span class="t">{e(t)}</span><span class="pt"></span>'
        f'<span class="n">{(paginas or {}).get(t, "00")}</span></div>' for t in titulos_sumario(d))
    resumo_tab = [[ca["id"], ca["descricao"], STATUS[ca["status"]]] for ca in d["cas"]]
    ad = d.get("ambiente_dados") or {}

    partes = [
        f'<section class="secao"><div class="sobre">EVIDÊNCIAS DE TESTE</div><div class="id">{e(d["chamado"])}</div>'
        f'<div class="tit">{e(d["titulo"])}</div><h1>Folha de rosto</h1>{tabela(["Campo", "Informação"], rosto, [27, 73])}</section>',
        f'<section class="secao"><h1>Histórico de alterações</h1>{tabela(["Versão", "Data", "Descrição", "Autor"], hist, [10, 15, 55, 20])}</section>',
        f'<section class="secao"><h1>Sumário</h1>{sumario}</section>',
        f'<section class="secao"><h1>Resumo</h1>{paragrafos(d["resumo"])}{tabela(["CA", "Descrição", "Resultado"], resumo_tab, [11, 68, 21])}</section>',
        f'<section class="secao"><h1>Ambiente, usuário e dados usados</h1>{paragrafos(ad.get("paragrafos"))}'
        + (tabela(ad["tabela"]["colunas"], ad["tabela"]["linhas"]) if ad.get("tabela") else "")
        + paragrafos(ad.get("paragrafos_apos_tabela")) + figuras(ad.get("figuras")) + "</section>",
    ]
    for ca in d["cas"]:
        partes.append(f'<section class="secao"><h1>{e(ca["id"])} — {e(ca["descricao"])} — {STATUS[ca["status"]]}</h1>'
                      f'{paragrafos(ca["paragrafos"])}{figuras(ca.get("figuras"))}</section>')
    return f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><style>{css()}</style></head><body>{"".join(partes)}</body></html>'


def html_capa(d: dict) -> str:
    dia, mes, ano = d["data"].split("/")
    f = FONTES.as_uri()
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: InterDoc; src: url('{f}/Inter-Regular.otf'); font-weight: 400; }}
@font-face {{ font-family: InterDoc; src: url('{f}/Inter-Bold.otf'); font-weight: 700; }}
@page {{ size: A4; margin: 0; }}
body {{ margin: 0; font-family: InterDoc, sans-serif; }}
.capa {{ width: 210mm; height: 297mm; position: relative; color: #fff;
         background: url('{(ASSETS / "capa-fundo.jpg").as_uri()}') no-repeat 0 0 / 210mm 297mm; }}
.bloco {{ position: absolute; left: 17mm; right: 17mm; top: 109mm; }}
.sobre {{ color: {VERDE}; font-weight: 700; font-size: 12pt; letter-spacing: .2pt; }}
.id {{ font-weight: 700; font-size: 36pt; margin: 8pt 0 6pt; line-height: 1.1; }}
.tit {{ font-size: 18pt; line-height: 1.35; max-width: 160mm; }}
.linha {{ width: 23mm; height: 2.2pt; background: {VERDE}; margin: 16pt 0 14pt; }}
.meta {{ font-size: 12pt; color: #c8d6e6; }}
.rod {{ position: absolute; left: 17mm; top: 268mm; font-size: 11.5pt; line-height: 1.6; }}
.rod .b {{ color: #c8d6e6; }}
</style></head><body><div class="capa">
<div class="bloco"><div class="sobre">EVIDÊNCIAS DE TESTE</div><div class="id">{e(d["chamado"])}</div>
<div class="tit">{e(d["titulo"])}</div><div class="linha"></div>
<div class="meta">Sprint {e(str(d["sprint"]))} &nbsp;·&nbsp; Ambiente de homologação ({e(d["ambiente"].get("nome", "Staging").lower())})</div></div>
<div class="rod"><div>{e(d["cliente"].split(" (")[0])}</div>
<div class="b">Elaborado por {e(d["empresa"])} &nbsp;·&nbsp; {MESES[int(mes) - 1].capitalize()} de {ano}</div></div>
</div></body></html>"""


# ---------------------------------------------------------------- render
MARGEM = {"top": "37mm", "bottom": "20mm", "left": "20mm", "right": "20mm"}


def render(browser, html_doc: str, destino: Path, tmp: Path, margem=None):
    arq = tmp / (destino.stem + ".html")
    arq.write_text(html_doc, encoding="utf-8")
    pg = browser.new_page()
    pg.goto(arq.as_uri(), wait_until="load")
    pg.evaluate("document.fonts.ready")
    pg.pdf(path=str(destino), format="A4", print_background=True, margin=margem or MARGEM)
    pg.close()


def localizar_paginas(pdf: Path, titulos: list[str], deslocamento: int) -> dict[str, int]:
    """Página (contando a capa) onde cada seção começa: o título h1 no alto da página."""
    doc = pymupdf.open(pdf)
    achados = {}
    sem_esp = lambda x: re.sub(r"\s+", "", x)
    for i, page in enumerate(doc):
        if i < 3:  # folha de rosto, histórico e sumário
            continue
        topo = sem_esp(page.get_text("text", clip=pymupdf.Rect(0, 90, page.rect.width, 200)))
        for t in titulos:
            if t not in achados and topo.startswith(sem_esp(t)[:35]):
                achados[t] = i + 1 + deslocamento
    return achados


def carimbar(doc: pymupdf.Document, d: dict) -> None:
    total = len(doc)
    reg = str(FONTES / "Inter-Regular.otf")
    cinza = tuple(int(CINZA[i:i + 2], 16) / 255 for i in (1, 3, 5))
    verde = tuple(int(VERDE[i:i + 2], 16) / 255 for i in (1, 3, 5))
    escuro = tuple(int(TEXTO[i:i + 2], 16) / 255 for i in (1, 3, 5))
    fnt = pymupdf.Font(fontfile=reg)
    esq = f"{d['empresa']}  ·  {d['chamado']} – Evidências de Teste  ·  v{d['versao']}"
    for i, page in enumerate(doc):
        if i == 0:
            continue
        page.insert_image(pymupdf.Rect(56.7, 24.95, 536.7, 102.2), filename=str(ASSETS / "cabecalho.jpg"))
        page.draw_line((56.7, 797.5), (538.6, 797.5), color=verde, width=0.6)
        page.insert_font(fontname="iReg", fontfile=reg)
        page.insert_text((56.7, 812), esq, fontname="iReg", fontsize=8, color=cinza)
        partes = (("Página ", 8, cinza), (str(i + 1), 10, escuro), (" de ", 8, cinza), (str(total), 10, escuro))
        x = 538.6 - sum(fnt.text_length(t, fontsize=s) for t, s, _ in partes)
        for txt, tam, cor in partes:
            page.insert_text((x, 812), txt, fontname="iReg", fontsize=tam, color=cor)
            x += fnt.text_length(txt, fontsize=tam)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    arq = Path(sys.argv[1]).resolve()
    base = arq.parent
    d = carregar(arq)
    erros = validar(d, base)
    if erros:
        print("PDF NÃO GERADO. Problemas:", file=sys.stderr)
        for x in erros:
            print(f"  - {x}", file=sys.stderr)
        return 1

    saida = base / f"Evidencias-{d['chamado']}.pdf"
    with tempfile.TemporaryDirectory() as t, sync_playwright() as pw:
        tmp = Path(t)
        b = pw.chromium.launch()
        render(b, html_capa(d), tmp / "capa.pdf", tmp, margem={"top": "0", "bottom": "0", "left": "0", "right": "0"})
        render(b, html_corpo(d, base, None), tmp / "corpo1.pdf", tmp)        # passada 1: descobrir páginas
        paginas = localizar_paginas(tmp / "corpo1.pdf", titulos_sumario(d), deslocamento=1)
        faltam = [x for x in titulos_sumario(d) if x not in paginas]
        if faltam:
            print(f"aviso: sem página no sumário para: {faltam}", file=sys.stderr)
        render(b, html_corpo(d, base, paginas), tmp / "corpo2.pdf", tmp)      # passada 2: sumário final
        b.close()
        doc = pymupdf.open(tmp / "capa.pdf")
        doc.insert_pdf(pymupdf.open(tmp / "corpo2.pdf"))
        carimbar(doc, d)
        doc.set_metadata({"title": f"Evidências de Teste — {d['chamado']}", "author": d["empresa"],
                          "subject": d["titulo"], "creator": "sgad-evidencias"})
        doc.save(saida, garbage=4, deflate=True)
    print(f"PDF gerado: {saida}  ({len(pymupdf.open(saida))} páginas, {datetime.now():%d/%m/%Y %H:%M})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
