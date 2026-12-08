#!/usr/bin/env python3
"""Gera o Painel de Inbound SISPRO como HTML estático (depois criptografado pelo StatiCrypt).

Uso: python3 gerar_painel.py <pasta_com_jsons> <saida.html>
Arquivos (qualquer um pode faltar: a seção correspondente avisa que ficou sem dados):
  google_campanhas.json, google_mes.json, meta_campanhas.json, meta_mes.json, rd_conversoes.json
"""
import json, sys, os, html, math, datetime
from zoneinfo import ZoneInfo

src, out = sys.argv[1], sys.argv[2]
E = html.escape


def L(n):
    p = os.path.join(src, n)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


gc, gm, mc, mm, rd = (L("google_campanhas.json"), L("google_mes.json"), L("meta_campanhas.json"),
                      L("meta_mes.json"), L("rd_conversoes.json"))
rows = lambda d: (d or {}).get("rows") or []
metav = lambda d, k, dflt="": next((m["value"] for m in (d or {}).get("meta", []) if m["label"] == k), dflt)
now = datetime.datetime.now(ZoneInfo("America/Sao_Paulo"))
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
         "outubro", "novembro", "dezembro"]


def num(v, dec=0):
    if v is None:
        return "—"
    return f"{v:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def brl(v, dec=2):
    return "—" if v is None else "R$ " + num(v, dec)


def pct(v):
    return "—" if v is None else num(v, 2) + "%"


# ---------- agregados do mês ----------
mes_ref = now.strftime("%Y-%m")
gmr = [r for r in rows(gm) if r["dia"].startswith(mes_ref)]
mmr = [r for r in rows(mm) if r["dia"].startswith(mes_ref)]
days = sorted({r["dia"] for r in gmr} | {r["dia"] for r in mmr})
gd = {r["dia"]: r for r in gmr}
md = {r["dia"]: r for r in mmr}
g_inv = sum(r["investimento"] for r in gmr); m_inv = sum(r["investimento"] for r in mmr)
g_conv = sum(r["conversoes"] for r in gmr); m_leads = sum((r.get("leads") or 0) for r in mmr)
g_cli = sum(r["cliques"] for r in gmr); m_cli = sum(r["cliques_link"] for r in mmr)
tot_inv = g_inv + m_inv; tot_leads = g_conv + m_leads
cpl = tot_inv / tot_leads if tot_leads else None
rd_conv = sum(r["conversoes"] for r in rows(rd)); rd_vis = sum(r["visitas"] for r in rows(rd))
mes_nome = f"{MESES[now.month - 1]} de {now.year}"


# ---------- gráfico de barras empilhadas (SVG) ----------
def stacked(series_a, series_b, fmt, title_id):
    W, H, pl, pr, pt, pb = 760, 240, 56, 12, 14, 30
    n = max(len(days), 1)
    tot = [a + b for a, b in zip(series_a, series_b)] or [0]
    mx = max(tot) or 1
    mag = 10 ** math.floor(math.log10(mx)); step = mag
    for m in (1, 2, 5, 10):
        if mx / (m * mag) <= 4:
            step = m * mag; break
    top = step * math.ceil(mx / step)
    ih = H - pt - pb; iw = W - pl - pr; bw = iw / n
    y = lambda v: pt + ih - v / top * ih
    s = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-labelledby="{title_id}" preserveAspectRatio="xMidYMid meet">']
    t = 0
    while t <= top + 1e-9:
        yy = y(t)
        s.append(f'<line x1="{pl}" x2="{W-pr}" y1="{yy:.1f}" y2="{yy:.1f}" class="grid"/>')
        s.append(f'<text x="{pl-8}" y="{yy+4:.1f}" text-anchor="end" class="ax">{fmt(t)}</text>')
        t += step
    for i, d in enumerate(days):
        x = pl + i * bw + bw * 0.18; w = bw * 0.64
        a, b = series_a[i], series_b[i]
        ya = y(a); yb = y(a + b)
        lbl = f"{d[8:10]}/{d[5:7]} · Google {fmt(a)} · Meta {fmt(b)}"
        s.append(f'<g><title>{E(lbl)}</title>')
        if a > 0: s.append(f'<rect x="{x:.1f}" y="{ya:.1f}" width="{w:.1f}" height="{(y(0)-ya):.1f}" class="bg"/>')
        if b > 0: s.append(f'<rect x="{x:.1f}" y="{yb:.1f}" width="{w:.1f}" height="{(ya-yb):.1f}" class="bm"/>')
        s.append('</g>')
        if n <= 16 or i % 2 == 0 or i == n - 1:
            s.append(f'<text x="{x + w/2:.1f}" y="{H-10}" text-anchor="middle" class="ax">{d[8:10]}</text>')
    s.append('</svg>')
    return "".join(s)


ga = [gd.get(d, {}).get("investimento", 0) for d in days]; ma = [md.get(d, {}).get("investimento", 0) for d in days]
gl = [gd.get(d, {}).get("conversoes", 0) for d in days]; ml = [(md.get(d, {}).get("leads") or 0) for d in days]
chart_inv = stacked(ga, ma, lambda v: num(v, 0), "t-inv")
chart_lead = stacked(gl, ml, lambda v: num(v, 0), "t-lead")


# ---------- tabelas ----------
def table(head, body_rows, num_cols):
    h = "".join(f'<th class="{"n" if i in num_cols else ""}">{E(c)}</th>' for i, c in enumerate(head))
    b = "".join("<tr>" + "".join(f'<td class="{"n" if i in num_cols else ""}">{c}</td>' for i, c in enumerate(r)) + "</tr>"
                for r in body_rows)
    if not body_rows:
        b = f'<tr><td colspan="{len(head)}" class="empty">Nenhuma linha nesta atualização.</td></tr>'
    return f'<div class="tw"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def chip(t, cls=""):
    return f'<span class="chip {cls}">{E(str(t))}</span>'


def aviso(nome):
    return f'<div class="notice">Sem dados do {E(nome)} nesta atualização: a coleta falhou. Os números desta fonte voltam na próxima atualização bem-sucedida.</div>'


g_rows = sorted(rows(gc), key=lambda r: -r["investimento"])
g_tab = aviso("Google Ads") if gc is None else table(
    ["Campanha", "Tipo", "Investimento", "Impressões", "Cliques", "CTR", "CPC", "Conversões", "Custo/conv."],
    [[E(r["campanha"]), chip(r["tipo"]), brl(r["investimento"]), num(r["impressoes"]), num(r["cliques"]), pct(r["ctr"]),
      brl(r["cpc"]), num(r["conversoes"], 1),
      brl(r["custo_conversao"]) if r["custo_conversao"] is not None else chip("sem conversão", "warn")]
     for r in g_rows], {2, 3, 4, 5, 6, 7, 8})
m_rows = sorted(rows(mc), key=lambda r: -r["investimento"])
m_tab = aviso("Meta Ads") if mc is None else table(
    ["Campanha", "Objetivo", "Investimento", "Impressões", "Alcance", "Cliques no link", "CPC", "Resultados", "Custo/resultado"],
    [[E(r["campanha"]), chip(r["objetivo"]), brl(r["investimento"]), num(r["impressoes"]), num(r["alcance"]),
      num(r["cliques_link"]), brl(r["cpc"]),
      f'{num(r["resultados"])} <span class="sub">{E(r["tipo_resultado"] or "")}</span>', brl(r["custo_resultado"])]
     for r in m_rows], {2, 3, 4, 5, 6, 7, 8})
TIPO = {"LandingPage": "Landing page", "LandingPage::Popup": "Pop-up", "LandingPage::Embeddable": "Formulário",
        "Popup": "Pop-up", "Forms": "Formulário"}
rd_tab = aviso("RD Station") if rd is None else table(
    ["Ativo", "Tipo", "Visitas", "Conversões", "Taxa"],
    [[f'<code>{E(r["ativo"] or "")}</code>', chip(TIPO.get(r["tipo"], r["tipo"])), num(r["visitas"]),
      num(r["conversoes"]), pct(r["taxa"]) if r["visitas"] else "—"] for r in rows(rd)], {2, 3, 4})

p = (rd or {}).get("periodo", {})
fmt_d = lambda s: f"{s[8:10]}/{s[5:7]}" if s else "?"
rd_per = f'{fmt_d(p.get("start_date", ""))} a {fmt_d(p.get("end_date", ""))}'


def sync(d):
    v = metav(d, "Sincronizado em")
    return f"dados de {v}" if v else "sem dados"


def kpi(label, value, foot):
    return f'<div class="kpi"><div class="kl">{label}</div><div class="kv">{value}</div><div class="kf">{foot}</div></div>'


kpis = "".join([
    kpi("Investimento no mês", brl(tot_inv), f'<i class="dot g"></i>Google {brl(g_inv)} · <i class="dot m"></i>Meta {brl(m_inv)}'),
    kpi("Leads e conversões de mídia", num(tot_leads, 0), f'<i class="dot g"></i>Google {num(g_conv,0)} · <i class="dot m"></i>Meta {num(m_leads,0)}'),
    kpi("Custo por lead (mídia)", brl(cpl), "Investimento total ÷ conversões Google + leads Meta"),
    kpi("Conversões no RD Station", num(rd_conv), f'{num(rd_vis)} visitas em landing pages e pop-ups'),
])
faltando = [n for n, d in (("Google Ads", gm), ("Meta Ads", mm)) if d is None]
alerta_kpi = (f'<div class="notice">Totais do mês sem {E(" e ".join(faltando))}: a coleta dessa fonte falhou nesta atualização.</div>'
              if faltando else "")

page = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta name="referrer" content="no-referrer">
<title>Painel de Inbound SISPRO</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;600;700&family=Quicksand:wght@500;600;700&display=swap">
<style>
:root {{
  --navy:#243469; --blue:#3f61aa; --red:#b70e0c;
  --bg:#f5f7fb; --surface:#ffffff; --fg:#18213d; --muted:#5b6585; --line:#dfe4ef; --soft:#eef2f9;
  --head-bg:#243469; --head-fg:#ffffff; --head-muted:#c3cde6;
  --c-google:#3f61aa; --c-meta:#b70e0c; --warn-bg:#fdf1e6; --warn-fg:#8a4a07;
  --f-display:"Quicksand", "Segoe UI", system-ui, sans-serif; --f-body:"Open Sans", "Segoe UI", system-ui, sans-serif;
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
  --bg:#0f1426; --surface:#161d35; --fg:#e7ebf6; --muted:#9aa5c4; --line:#283255; --soft:#1c2442;
  --head-bg:#1a2550; --head-fg:#ffffff; --head-muted:#aab6da; --c-google:#7f9be0; --c-meta:#f0625f;
  --warn-bg:#3a2a14; --warn-fg:#f3c58a; color-scheme:dark }} }}
* {{ box-sizing:border-box }}
html, body {{ margin:0 }}
body {{ background:var(--bg); color:var(--fg); font-family:var(--f-body); font-size:14px; line-height:1.5; -webkit-text-size-adjust:100% }}
.wrap {{ max-width:1180px; margin:0 auto; padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)) }}
header {{ background:var(--head-bg); color:var(--head-fg) }}
header .wrap {{ padding-block:28px 26px; display:flex; flex-wrap:wrap; gap:12px 32px; align-items:flex-end; justify-content:space-between }}
h1 {{ font-family:var(--f-display); font-weight:700; font-size:clamp(24px, 4vw, 32px); margin:0; letter-spacing:.2px; text-wrap:balance }}
.eyebrow {{ font-size:12px; text-transform:uppercase; letter-spacing:1.2px; color:var(--head-muted); margin-bottom:4px }}
.stamp {{ font-size:13px; color:var(--head-muted); text-align:right }}
.stamp b {{ color:var(--head-fg); font-weight:600 }}
main.wrap {{ padding-block:24px 48px; display:grid; gap:28px }}
.kpis {{ display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:1px; background:var(--line); border:1px solid var(--line); border-radius:10px; overflow:hidden }}
.kpi {{ background:var(--surface); padding:16px 18px; display:grid; gap:4px; align-content:start }}
.kl {{ font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.8px; font-weight:600 }}
.kv {{ font-family:var(--f-display); font-size:28px; font-weight:700; font-variant-numeric:tabular-nums }}
.kf {{ font-size:12.5px; color:var(--muted) }}
.dot {{ display:inline-block; width:8px; height:8px; border-radius:2px; margin-right:4px; vertical-align:0 }}
.dot.g {{ background:var(--c-google) }} .dot.m {{ background:var(--c-meta) }}
h2 {{ font-family:var(--f-display); font-size:19px; font-weight:700; margin:0; text-wrap:balance }}
.sec {{ display:grid; gap:12px; min-width:0 }}
.sh {{ display:flex; flex-wrap:wrap; justify-content:space-between; align-items:baseline; gap:4px 16px }}
.sh p {{ margin:0; color:var(--muted); font-size:13px }}
.charts {{ display:grid; grid-template-columns:repeat(2, minmax(0,1fr)); gap:20px }}
.panel {{ background:var(--surface); border:1px solid var(--line); border-radius:10px; padding:16px; display:grid; gap:8px; min-width:0 }}
.panel h3 {{ margin:0; font-size:14px; font-weight:600 }}
.legend {{ display:flex; flex-wrap:wrap; gap:4px 14px; font-size:12.5px; color:var(--muted) }}
svg {{ width:100%; height:auto; display:block }}
svg .grid {{ stroke:var(--line); stroke-width:1 }}
svg .ax {{ fill:var(--muted); font-size:11px; font-family:var(--f-body) }}
svg .bg {{ fill:var(--c-google) }} svg .bm {{ fill:var(--c-meta) }}
.tw {{ overflow-x:auto; background:var(--surface); border:1px solid var(--line); border-radius:10px; -webkit-overflow-scrolling:touch }}
table {{ border-collapse:collapse; width:100%; min-width:760px; font-variant-numeric:tabular-nums }}
th, td {{ padding:9px 12px; text-align:left; border-bottom:1px solid var(--line); vertical-align:top }}
th {{ font-size:11.5px; text-transform:uppercase; letter-spacing:.6px; color:var(--muted); font-weight:600; background:var(--soft); white-space:nowrap }}
td.n, th.n {{ text-align:right; white-space:nowrap }}
td.empty {{ color:var(--muted); text-align:center; padding:20px }}
tbody tr:last-child td {{ border-bottom:0 }}
.chip {{ display:inline-block; font-size:11.5px; padding:1px 8px; border-radius:999px; background:var(--soft); color:var(--muted); white-space:nowrap; border:1px solid var(--line) }}
.chip.warn {{ background:var(--warn-bg); color:var(--warn-fg); border-color:transparent }}
.notice {{ background:var(--warn-bg); color:var(--warn-fg); border-radius:10px; padding:12px 16px; font-size:13px }}
.sub {{ display:block; font-size:11.5px; color:var(--muted) }}
code {{ font-family:ui-monospace, SFMono-Regular, Menlo, monospace; font-size:12.5px }}
.badge {{ font-size:12px; font-weight:700; color:#fff; border-radius:4px; padding:1px 7px; margin-right:8px; vertical-align:2px }}
.badge.g {{ background:var(--blue) }} .badge.m {{ background:var(--red) }} .badge.r {{ background:var(--navy) }}
footer {{ color:var(--muted); font-size:12.5px; border-top:1px solid var(--line); padding-top:16px }}
@media (max-width: 860px) {{ .kpis {{ grid-template-columns:repeat(2, minmax(0,1fr)) }} .charts {{ grid-template-columns:minmax(0,1fr) }} }}
@media (max-width: 420px) {{ .kpis {{ grid-template-columns:minmax(0,1fr) }} .stamp {{ text-align:left }} }}
</style>
</head>
<body>
<header><div class="wrap">
  <div><div class="eyebrow">Grupo SISPRO · Marketing</div><h1>Painel de Inbound SISPRO</h1></div>
  <div class="stamp">Mês de referência: <b>{mes_nome}</b><br>Página gerada em <b>{now.strftime('%d/%m/%Y às %H:%M')}</b> (Brasília)</div>
</div></header>
<main class="wrap">
  {alerta_kpi}
  <section class="kpis" aria-label="Resumo do mês">{kpis}</section>
  <section class="charts">
    <div class="panel"><h3 id="t-inv">Investimento por dia (R$)</h3>
      <div class="legend"><span><i class="dot g"></i>Google Ads</span><span><i class="dot m"></i>Meta Ads</span></div>{chart_inv}</div>
    <div class="panel"><h3 id="t-lead">Conversões e leads por dia</h3>
      <div class="legend"><span><i class="dot g"></i>Conversões Google</span><span><i class="dot m"></i>Leads Meta</span></div>{chart_lead}</div>
  </section>
  <section class="sec"><div class="sh"><h2><span class="badge g">G</span>Google Ads · campanhas ativas</h2><p>{E(metav(gc, "Conta", "SISPRO"))} · acumulado desde o início · {num(g_cli)} cliques no mês · {sync(gc)}</p></div>{g_tab}</section>
  <section class="sec"><div class="sh"><h2><span class="badge m">M</span>Meta Ads · campanhas ativas</h2><p>{E(metav(mc, "Conta", "SISPRO Ads"))} · acumulado desde o início · {num(m_cli)} cliques no link no mês · {sync(mc)}</p></div>{m_tab}</section>
  <section class="sec"><div class="sh"><h2><span class="badge r">RD</span>RD Station · conversões por ativo</h2><p>Período {rd_per} · ativos com visitas ou conversões · {sync(rd)}</p></div>{rd_tab}</section>
  <footer>Dados de Google Ads, Meta Ads e RD Station Marketing, atualizados automaticamente de segunda a sexta, a cada 30 minutos, das 8h30 às 17h30. Investimento e cliques do mês consideram o mês corrente; as tabelas de campanhas mostram o acumulado desde o início de cada campanha ativa.</footer>
</main>
</body>
</html>
"""
with open(out, "w", encoding="utf-8") as f:
    f.write(page)
print("ok painel gerado")
