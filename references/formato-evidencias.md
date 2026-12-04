# Formato do evidencias.json

O modelo visual é `exemplo-G2MDS-1347.pdf` (anonimizado). Abra-o só se precisar ver o layout; a estrutura está toda descrita aqui. Capa, cabeçalho, rodapé, sumário e numeração de figuras são gerados pelo `gerar_pdf.py`: não escreva nada disso no JSON.

## Schema

Os comentários `//` são só explicação; o arquivo real é JSON puro.

```json
{
  "chamado": "G2MDS-1347",                      // identificador da tarefa (PROJETO-NÚMERO)
  "titulo": "Garantir a unicidade do número do Empenho por exercício financeiro",
  "sprint": "25",
  "data": "03/12/2026",                          // data do documento (DD/MM/AAAA)
  "versao": "1.0",                               // opcional; padrão 1.0
  "historico": [                                 // opcional na 1ª versão (gerado sozinho)
    {"versao": "1.1", "data": "03/12/2026", "descricao": "CA03 atualizado com ...", "autor": "Nome"},
    {"versao": "1.0", "data": "02/12/2026", "descricao": "Criação do documento com as evidências dos CA01 a CA05.", "autor": "Nome"}
  ],
  "ambiente": {"nome": "Staging", "url": "https://sgad-staging...", "versao_sgad": "1.987"},
  "resumo": "1 a 3 frases: placar dos CAs, o principal resultado e o motivo de qualquer CA não executado.",
  "ambiente_dados": {
    "paragrafos": [
      "Testes feitos em 02/12/2026 no staging (URL), versão SGAD 1.987.",
      "O usuário foi <login>, perfil Administrador, exibido como <nome no sistema>. <Onde/como o dado foi informado.>",
      "<Contexto dos dados.> Antes do teste, estes eram os empenhos usados:"
    ],
    "tabela": {"colunas": ["Solicitação", "Tipo", "Tela", "Empenho"],
               "linhas": [["2026.09_01.12.2.1", "Solicitação (principal)", "Conta Bancária", "8181"]]},
    "paragrafos_apos_tabela": [],                // opcional
    "figuras": [{"id": "dados-conta-bancaria", "legenda": "Conta Bancária, aba Todos: número das solicitações"}]
  },
  "cas": [
    {"id": "CA01",
     "descricao": "Impedir Empenho duplicado entre solicitações principais",
     "status": "aprovado",                       // aprovado | nao_executado | reprovado (bloqueia o PDF)
     "paragrafos": ["Em Lançamentos – Conta Bancária, aba A Empenhar, foi informado ... O sistema impediu a gravação e mostrou: \"<mensagem exata>\". A célula Empenho ficou vazia."],
     "figuras": [{"id": "ca01-edicao", "legenda": "Campo Empenho aberto para edição na solicitação 2026.12_01.1.3.1"},
                 {"id": "ca01-mensagem", "legenda": "Mensagem de duplicidade após informar 8181; Empenho não gravado"}]}
  ]
}
```

Vem do `~/.sgad/config.json` (e pode ser sobrescrito no JSON): `autor {nome, cargo}`, `empresa` (Hammer Consult), `projeto` ((GI-19) SGAD), `cliente` (Ministério Público de Minas Gerais (MPMG)).

Regras de validação: CA `aprovado` precisa de pelo menos uma figura; todo CA precisa de `paragrafos`; cada figura precisa existir em `prints/<id>.png` e aparecer uma vez só.

## Estilo de escrita (igual ao exemplo)

- **Público:** a gestão. Diga o que foi feito, com quais dados e o que o sistema respondeu. Nada de seletor, código ou detalhe de implementação.
- **Texto do CA**, em 1 a 3 parágrafos: (1) tela e aba onde a ação foi feita; (2) o dado usado e por que ele testa o CA ("Esse número já está na solicitação principal X"); (3) a resposta do sistema, com a mensagem exata entre aspas; (4) o estado final ("A célula Empenho ficou vazia").
- **Ressalvas** ficam num parágrafo à parte, quando o teste cobriu só parte do CA ("A herança no momento em que a principal recebe o empenho não foi observada, porque ...").
- **Não executado:** a regra ou limitação que impediu o teste, de onde ela veio ("informada pela Analista de Requisitos em 02/12/2026") e o que é preciso para testar.
- **Legendas:** descrevem o que a figura mostra, com o identificador do registro ("Complementação 2026.12_01.5.4.1.C.1 com o Empenho 123 em edição"). Não escreva "Figura N": o número é automático.
- Normalmente são duas figuras por CA: o momento da ação e o resultado.
- Nomes de tela como no sistema ("Lançamentos – Conta Bancária", "aba A Empenhar"). Datas DD/MM/AAAA.
