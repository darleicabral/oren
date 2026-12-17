# Base de conhecimento — TOTVS Gestão Educacional (RM)

Fontes (TDN, espaço LRM):
- https://tdn.totvs.com/display/public/LRM/Portal+do+Aluno
- https://tdn.totvs.com/display/public/LRM/Educacional

## Status
Em montagem. O conteúdo das páginas ainda não foi baixado.

## Como gerar
Requisitos: Python 3 e `pip install markdownify beautifulsoup4`.

1. Baixar as páginas (1 requisição por segundo; para sozinho se o site bloquear; retoma de onde parou):
   ```
   python3 ferramentas/crawl_tdn.py _crawl LRM "Portal do Aluno" "Educacional"
   ```
2. Converter para Markdown:
   ```
   python3 ferramentas/build_kb.py _crawl conteudo
   ```

Resultado: `conteudo/INDICE.md` mais uma pasta por árvore. Cada página vira um `.md` com título, link de origem, data de atualização e rótulos.
