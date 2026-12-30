#!/usr/bin/env python3
"""Aplica o visual do Grupo SISPRO na tela de senha do StatiCrypt. Uso: python3 tela_entrada.py <arquivo já trancado>"""
import base64, os, re, sys
PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "indicadores")
TIPO = {"woff2": "font/woff2", "jpg": "image/jpeg", "png": "image/png"}


def embute(m):
    with open(os.path.join(PASTA, "ativos", m[1]), "rb") as f:
        return f"data:{TIPO[m[1].rsplit('.', 1)[1]]};base64," + base64.b64encode(f.read()).decode()


with open(os.path.join(PASTA, "entrada.css"), encoding="utf-8") as f:
    css = re.sub(r"\{\{ativo:([\w.-]+)\}\}", embute, f.read())
with open(sys.argv[1], encoding="utf-8") as f:
    html = f.read()
i = html.index("</head>")                       # o primeiro é o da tela de senha
html = html[:i] + "<style>" + css + "</style>" + '<meta name="robots" content="noindex,nofollow">' + html[i:]
with open(sys.argv[1], "w", encoding="utf-8") as f:
    f.write(html)
print("tela de entrada aplicada")
