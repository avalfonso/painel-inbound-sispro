#!/usr/bin/env python3
"""Gera o Painel de Inbound SISPRO como HTML estático (depois criptografado pelo StatiCrypt).

Uso: python3 gerar_painel.py <pasta_com_jsons> <saida.html>
Arquivos (qualquer um pode faltar: o bloco correspondente avisa que está sem dados):
  google_campanhas.json, google_mes.json, meta_campanhas.json, meta_mes.json, rd_conversoes.json
Layout pensado para uma TV/monitor (tela cheia, sem rolagem) e que vira coluna única no celular.
"""
import json, sys, os, html, datetime, calendar
from zoneinfo import ZoneInfo

src, out = sys.argv[1], sys.argv[2]
AQUI = os.path.dirname(os.path.abspath(__file__))
E = lambda s: html.escape(str(s if s is not None else ""))


def L(n):
    p = os.path.join(src, n)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


gc, gm, mc, mm, rd = (L("google_campanhas.json"), L("google_mes.json"), L("meta_campanhas.json"),
                      L("meta_mes.json"), L("rd_conversoes.json"))
rows = lambda d: (d or {}).get("rows") or []
metav = lambda d, k: next((m["value"] for m in (d or {}).get("meta", []) if m["label"] == k), None)
now = datetime.datetime.now(ZoneInfo("America/Sao_Paulo"))
with open(os.path.join(AQUI, "logo.b64")) as f:
    LOGO = f.read().strip()


def num(v, dec=0):
    if v is None:
        return "—"
    return f"{v:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def brl(v, dec=2):
    return "—" if v is None else "R$ " + num(v, dec)


def brl_auto(v):  # sem centavos a partir de R$ 100, como no painel original
    return "—" if v is None else brl(v, 0 if v >= 100 else 2)


def pct(v):
    return "—" if v is None else num(v, 2) + "%"


def dia_br(s):
    return f"{s[8:10]}/{s[5:7]}/{s[0:4]}" if s else ""


# ---------- totais do mês ----------
mes = now.strftime("%Y-%m")
dias_mes = [f"{mes}-{d:02d}" for d in range(1, now.day + 1)]
gmr = {r["dia"]: r for r in rows(gm) if r["dia"].startswith(mes)}
mmr = {r["dia"]: r for r in rows(mm) if r["dia"].startswith(mes)}
m_inv = sum(r["investimento"] for r in mmr.values()); m_leads = sum((r.get("leads") or 0) for r in mmr.values())
g_inv = sum(r["investimento"] for r in gmr.values()); g_cli = sum(r["cliques"] for r in gmr.values())
g_conv = sum(r["conversoes"] for r in gmr.values())
rd_rows = rows(rd)
rd_conv = sum(r["conversoes"] for r in rd_rows); rd_vis = sum(r["visitas"] for r in rd_rows)


# ---------- minigráfico diário (barras) ----------
def spark(serie, cor):
    vals = [v or 0 for v in serie]
    if not any(vals):
        return ""
    n, mx = len(vals), max(vals)
    w = 100 / max(n, 1)
    barras = "".join(
        f'<rect x="{i*w + w*0.15:.2f}" y="{30 - (v/mx*28 if mx else 0):.2f}" width="{w*0.7:.2f}" '
        f'height="{(v/mx*28 if mx else 0):.2f}" rx="0.6"/>' for i, v in enumerate(vals))
    return f'<svg class="sp-spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true" style="fill:{cor}">{barras}</svg>'


def kpi(cls, rotulo, valor, sub, sp="", vazio=False):
    if vazio:
        valor, sub, sp = "—", '<span class="sp-wait">aguardando dados</span>', ""
    return (f'<div class="sp-kpi {cls}"><div class="sp-kpi-l"><i></i>{rotulo}</div>'
            f'<div class="sp-kpi-v">{valor}</div><div class="sp-kpi-s">{sub}</div>{sp}</div>')


kpis = "".join([
    kpi("sp-k-meta", "Investimento Meta · mês", brl(m_inv), f"Conta SISPRO Ads",
        spark([mmr.get(d, {}).get("investimento") for d in dias_mes], "var(--c-meta)"), mm is None),
    kpi("sp-k-meta", "Leads Meta · mês", num(m_leads), f"CPL: <b>{brl(m_inv / m_leads) if m_leads else '—'}</b>",
        spark([mmr.get(d, {}).get("leads") for d in dias_mes], "var(--c-meta)"), mm is None),
    kpi("sp-k-google", "Investimento Google · mês", brl(g_inv), f"Cliques: <b>{num(g_cli)}</b>",
        spark([gmr.get(d, {}).get("investimento") for d in dias_mes], "var(--c-google)"), gm is None),
    kpi("sp-k-google", "Conversões Google · mês", num(g_conv), f"CPA: <b>{brl(g_inv / g_conv) if g_conv else '—'}</b>",
        spark([gmr.get(d, {}).get("conversoes") for d in dias_mes], "var(--c-google)"), gm is None),
    kpi("sp-k-rd", "Conversões RD · mês", num(rd_conv),
        f"Visitas: <b>{num(rd_vis)}</b> · taxa <b>{pct(rd_conv / rd_vis * 100) if rd_vis else '—'}</b>", "", rd is None),
])


# ---------- tabelas ----------
def faixa(v, media):
    if media is None or v is None:
        return ""
    if v <= media:
        return "sp-good"
    if v >= media * 1.3:
        return "sp-bad"
    return ""


def sem_dados(txt):
    return f'<div class="sp-empty">{E(txt)}</div>'


CURTO = {"Leads no site": "leads", "Leads (formulário)": "leads (form.)", "Leads": "leads",
         "Visualizações da LP": "visitas LP", "Cliques no link": "cliques"}

if mc is None:
    meta_tab = sem_dados("Sem dados do Meta Ads nesta atualização. Eles voltam automaticamente na próxima.")
else:
    mr = sorted(rows(mc), key=lambda r: -(r["investimento"] or 0))
    max_inv = max([r["investimento"] or 0 for r in mr] or [1]) or 1
    medias = {}
    for t in {r.get("tipo_resultado") for r in mr}:
        grupo = [r for r in mr if r.get("tipo_resultado") == t and r.get("resultados")]
        res = sum(r["resultados"] for r in grupo)
        medias[t] = (sum(r["investimento"] for r in grupo) / res) if res else None
    linhas = []
    for r in mr:
        sub = E(r.get("objetivo") or "") + (f" · desde {dia_br(r.get('inicio'))}" if r.get("inicio") else "")
        tipo = CURTO.get(r.get("tipo_resultado"), r.get("tipo_resultado") or "")
        barra = max(round((r["investimento"] or 0) / max_inv * 100), 2)
        linhas.append(
            f'<tr><td title="{E(r["campanha"])}">{E(r["campanha"])}<small>{sub}</small></td>'
            f'<td data-l="Invest." class="sp-inv" style="--w:{barra}%" title="{brl(r["investimento"])}">{brl(r["investimento"], 0)}</td>'
            f'<td data-l="Cliques">{num(r.get("cliques_link"))}</td><td data-l="CTR">{pct(r.get("ctr"))}</td>'
            f'<td data-l="CPC">{brl(r.get("cpc"))}</td>'
            f'<td data-l="Result.">{num(r.get("resultados"))}<small>{E(tipo)}</small></td>'
            f'<td data-l="Custo/res." class="{faixa(r.get("custo_resultado"), medias.get(r.get("tipo_resultado")))}">{brl_auto(r.get("custo_resultado"))}</td></tr>')
    meta_tab = ('<table class="sp-t"><colgroup><col><col style="width:14%"><col style="width:11%">'
                '<col style="width:10%"><col style="width:10%"><col style="width:12%"><col style="width:14%"></colgroup>'
                '<thead><tr><th>Campanha</th><th>Invest.</th><th>Cliques</th><th>CTR</th><th>CPC</th>'
                '<th>Result.</th><th>Custo/res.</th></tr></thead><tbody>'
                + ("".join(linhas) or '<tr><td colspan="7" class="sp-none">Nenhuma campanha ativa no momento.</td></tr>')
                + '</tbody></table>')

if gc is None:
    google_tab = sem_dados("Aguardando a sincronização do Google Ads. Os dados entram automaticamente assim que a conexão estiver configurada.")
else:
    gr = sorted(rows(gc), key=lambda r: -(r["investimento"] or 0))
    max_inv = max([r["investimento"] or 0 for r in gr] or [1]) or 1
    tconv = sum(r["conversoes"] or 0 for r in gr)
    media = sum(r["investimento"] or 0 for r in gr) / tconv if tconv else None
    linhas = []
    for r in gr:
        barra = max(round((r["investimento"] or 0) / max_inv * 100), 2)
        linhas.append(
            f'<tr><td title="{E(r["campanha"])}">{E(r["campanha"])}<small>{E(r.get("tipo"))} · CTR {pct(r.get("ctr"))}</small></td>'
            f'<td data-l="Invest." class="sp-inv sp-inv-g" style="--w:{barra}%" title="{brl(r["investimento"])}">{brl(r["investimento"], 0)}</td>'
            f'<td data-l="Cliques">{num(r.get("cliques"))}</td><td data-l="Conv.">{num(r.get("conversoes"))}</td>'
            f'<td data-l="CPA" class="{faixa(r.get("custo_conversao"), media)}">{brl_auto(r.get("custo_conversao"))}</td></tr>')
    google_tab = ('<table class="sp-t"><colgroup><col><col style="width:19%"><col style="width:14%"><col style="width:12%"><col style="width:17%"></colgroup>'
                  '<thead><tr><th>Campanha</th><th>Invest.</th><th>Cliques</th><th>Conv.</th><th>CPA</th></tr></thead><tbody>'
                  + ("".join(linhas) or '<tr><td colspan="5" class="sp-none">Nenhuma campanha ativa no momento.</td></tr>')
                  + '</tbody></table>')

# ---------- origem dos leads ----------
if rd is None or (mm is None and gm is None):
    origem = sem_dados("A origem dos leads aparece quando RD Station e ao menos uma mídia estiverem com dados.")
else:
    g_int = round(g_conv)
    pago = m_leads + g_int
    org = max(rd_conv - pago, 0)
    soma = (m_leads + g_int + org) or 1
    pc = lambda v: f"{round(v / soma * 100)}%"
    segs = "".join(f'<div style="flex:{v} 1 0;background:{c}" title="{t}: {num(v)}">{pc(v) if v / soma > 0.1 else ""}</div>'
                   for v, c, t in ((m_leads, "var(--c-meta)", "Meta Ads"), (g_int, "var(--c-google)", "Google Ads"),
                                   (org, "var(--c-org)", "Orgânico / outros")) if v)

    def lin(cor, rot, det, val, share="", cls=""):
        d = f'<div class="sp-ol-d">{det}</div>' if det else ""
        return (f'<i class="sp-dot {cls}" style="background:{cor}"></i><div class="sp-ol-l {cls}">{rot}{d}</div>'
                f'<div class="sp-ol-p {cls}">{share}</div><div class="sp-n {cls}">{num(val)}</div>')
    g_det = "sem dados do Google nesta atualização" if gm is None else None
    origem = (f'<div class="sp-ob">{segs}</div><div class="sp-ol">'
              + lin("var(--c-meta)", "Meta Ads", None, m_leads, pc(m_leads))
              + lin("var(--c-google)", "Google Ads", g_det, g_int, pc(g_int))
              + lin("var(--c-org)", "Orgânico / outros", "estimativa: total RD menos o pago", org, pc(org))
              + '<div class="sp-hr"></div>'
              + lin("var(--sp-azul)", "Total pago", None, pago, pc(pago))
              + lin("var(--c-rd)", "Total RD Station", None, rd_conv, "", "sp-tot")
              + "</div>")

# ---------- conversões por página ----------
TIPO = {"LandingPage": "landing page", "LandingPage::Popup": "pop-up", "Popup": "pop-up",
        "LandingPage::Embeddable": "formulário", "Forms": "formulário"}
if rd is None:
    rd_bars = sem_dados("Sem dados do RD Station nesta atualização.")
else:
    conv = sorted([r for r in rd_rows if r["conversoes"] > 0], key=lambda r: (-r["conversoes"], -r["visitas"]))
    mx = max([r["conversoes"] for r in conv] or [1])
    itens = []
    for i, r in enumerate(conv):
        tip = (f'{r["ativo"]} — {TIPO.get(r["tipo"], r["tipo"])} · {num(r["conversoes"])} conversões · '
               f'{num(r["visitas"])} visitas' + (f' · taxa {pct(r["taxa"])}' if r.get("taxa") is not None else ""))
        itens.append(f'<div class="sp-bar{" sp-top" if i == 0 else ""}" title="{E(tip)}"><span class="sp-bar-l">{E(r["ativo"])}</span>'
                     f'<span class="sp-bar-t"><i style="width:{max(r["conversoes"] / mx * 100, 2):.1f}%"></i></span>'
                     f'<b>{num(r["conversoes"])}</b></div>')
    rd_bars = '<div class="sp-bars">' + ("".join(itens) or '<div class="sp-empty">Nenhuma conversão no mês até agora.</div>') + "</div>"


def chip(d):
    v = metav(d, "Sincronizado em")
    if d is None:
        return '<span class="sp-chip sp-chip-w">sem dados</span>'
    v = v or ""
    if v[:10] == now.strftime("%d/%m/%Y"):
        return f'<span class="sp-chip" title="Dados sincronizados em {E(v)}">{E(v[-5:])}</span>'
    return f'<span class="sp-chip sp-chip-w" title="Dados sincronizados em {E(v)}">{E(v[:5] + " " + v[-5:])}</span>'


p = (rd or {}).get("periodo", {})
rd_per = (f'{p["start_date"][8:10]}/{p["start_date"][5:7]} a {p["end_date"][8:10]}/{p["end_date"][5:7]}'
          if p.get("start_date") and p.get("end_date") else "mês")

dados_em = max([v for v in (metav(x, "Sincronizado em") for x in (mc, mm, gc, gm, rd)) if v] or [""],
               key=lambda s: (s[6:10], s[3:5], s[0:2], s[11:]))

page = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta name="referrer" content="no-referrer">
<meta name="theme-color" content="#243469">
<title>Painel de Inbound SISPRO</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;600;700&family=Quicksand:wght@600;700&display=swap">
<style>
:root{{--sp-azul:#243469;--sp-azul2:#3f61aa;--sp-verm:#b70e0c;--sp-verm2:#5a0a00;--sp-bg:#f3f5fa;--sp-card:#fff;--sp-line:#dfe4f0;--sp-txt:#1b2240;--sp-mut:#5b6584;
  --c-meta:#6246ea;--c-meta-t:#efecfd;--c-google:#188038;--c-google-t:#e8f4ec;--c-rd:#d9480f;--c-rd-t:#fdeee6;--c-org:#8a94b0;--c-ok:#188038;--c-bad:#c92a2a;--k:1}}
*{{box-sizing:border-box}}
html,body{{margin:0;background:var(--sp-bg)}}
body{{font-family:"Open Sans",system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--sp-txt);-webkit-text-size-adjust:100%}}
.sp{{display:flex;flex-direction:column;min-height:100vh}}
.sp-head{{background:linear-gradient(120deg,#1a2657 0%,var(--sp-azul) 45%,var(--sp-azul2) 100%);color:#fff;min-height:calc(60px*var(--k));flex:none;
  padding:calc(8px*var(--k)) max(16px,env(safe-area-inset-right)) calc(8px*var(--k)) max(16px,env(safe-area-inset-left));display:flex;align-items:center;gap:14px;position:relative}}
.sp-head::after{{content:"";position:absolute;left:0;right:0;bottom:0;height:3px;background:linear-gradient(90deg,var(--sp-verm),var(--sp-verm2))}}
.sp-logo{{width:calc(104px*var(--k));height:calc(37px*var(--k));flex:none;background:url(data:image/png;base64,{LOGO}) no-repeat left center/contain}}
.sp-head-txt{{flex:1;min-width:0;border-left:1px solid rgba(255,255,255,.3);padding-left:14px}}
.sp-head h1{{font-family:Quicksand,"Open Sans",sans-serif;font-weight:700;font-size:calc(19px*var(--k));margin:0;line-height:1.1}}
.sp-head p{{margin:3px 0 0;font-size:calc(11px*var(--k));color:rgba(255,255,255,.82);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.sp-clock{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
.sp-clock-h{{font-size:calc(24px*var(--k));font-weight:700;line-height:1}}
.sp-clock-s{{font-size:calc(10.5px*var(--k));color:rgba(255,255,255,.82);margin-top:4px}}
.sp-live{{display:inline-block;width:7px;height:7px;border-radius:50%;background:#4ade80;margin-right:5px;vertical-align:1px;box-shadow:0 0 0 0 rgba(74,222,128,.6);animation:pulse 2s infinite}}
@keyframes pulse{{70%{{box-shadow:0 0 0 6px rgba(74,222,128,0)}}100%{{box-shadow:0 0 0 0 rgba(74,222,128,0)}}}}
.sp-body{{padding:calc(10px*var(--k)) max(10px,env(safe-area-inset-right)) calc(10px*var(--k)) max(10px,env(safe-area-inset-left));display:grid;grid-template-rows:auto minmax(0,1fr) minmax(0,1fr);gap:calc(10px*var(--k));flex:1;min-height:0}}
.sp-kpis{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:calc(8px*var(--k))}}
.sp-kpi{{background:linear-gradient(180deg,var(--c-meta-t),#fff 70%);border:1px solid var(--sp-line);border-radius:12px;padding:calc(8px*var(--k)) calc(11px*var(--k)) calc(8px*var(--k)) calc(14px*var(--k));position:relative;overflow:hidden;min-width:0;box-shadow:0 1px 2px rgba(27,34,64,.05)}}
.sp-kpi::before{{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--c-meta)}}
.sp-k-google{{background:linear-gradient(180deg,var(--c-google-t),#fff 70%)}}.sp-k-google::before{{background:var(--c-google)}}
.sp-k-rd{{background:linear-gradient(180deg,var(--c-rd-t),#fff 70%)}}.sp-k-rd::before{{background:var(--c-rd)}}
.sp-kpi-l{{font-size:calc(9.5px*var(--k));font-weight:700;color:var(--sp-mut);text-transform:uppercase;letter-spacing:.3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.sp-kpi-l i{{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:5px;vertical-align:1px;background:var(--c-meta)}}
.sp-k-google .sp-kpi-l i{{background:var(--c-google)}}.sp-k-rd .sp-kpi-l i{{background:var(--c-rd)}}
.sp-kpi-v{{font-family:Quicksand,"Open Sans",sans-serif;font-size:calc(23px*var(--k));font-weight:700;margin-top:2px;font-variant-numeric:tabular-nums;line-height:1.1;white-space:nowrap}}
.sp-kpi-s{{font-size:calc(10.5px*var(--k));color:var(--sp-mut);margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;position:relative;z-index:1}}
.sp-kpi-s b{{color:var(--sp-txt)}}
.sp-spark{{position:absolute;right:calc(10px*var(--k));bottom:calc(8px*var(--k));width:30%;height:calc(30px*var(--k));opacity:.28}}
.sp-kpi-v,.sp-kpi-l{{position:relative;z-index:1}}
.sp-wait{{color:var(--c-rd);font-weight:600}}
.sp-row{{display:grid;gap:calc(10px*var(--k));min-height:0}}
.sp-rowA{{grid-template-columns:minmax(0,1.45fr) minmax(0,1fr)}}
.sp-rowB{{grid-template-columns:minmax(0,1.15fr) minmax(0,1fr)}}
.sp-sec{{background:var(--sp-card);border:1px solid var(--sp-line);border-top:3px solid var(--c-meta);border-radius:12px;padding:calc(9px*var(--k)) calc(12px*var(--k)) calc(10px*var(--k));display:flex;flex-direction:column;min-height:0;min-width:0;overflow:hidden;box-shadow:0 1px 2px rgba(27,34,64,.05)}}
.sp-s-google{{border-top-color:var(--c-google)}}.sp-s-rd{{border-top-color:var(--c-rd)}}
.sp-sec-h{{display:flex;align-items:center;gap:7px;margin-bottom:6px;flex:none;min-width:0}}
.sp-tag{{font-size:calc(9px*var(--k));font-weight:700;color:#fff;background:var(--c-meta);border-radius:999px;padding:2px 8px;letter-spacing:.3px;text-transform:uppercase;white-space:nowrap}}
.sp-tag.g{{background:var(--c-google)}}.sp-tag.r{{background:var(--c-rd)}}
.sp-sec h2{{font-family:Quicksand,"Open Sans",sans-serif;font-size:calc(14.5px*var(--k));font-weight:700;color:var(--sp-azul);margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.sp-sec-n{{font-size:calc(10px*var(--k));color:var(--sp-mut);margin-left:auto;white-space:nowrap;display:flex;align-items:center;gap:6px}}
.sp-chip{{font-size:calc(9.5px*var(--k));font-weight:600;color:var(--sp-mut);background:#eef1f8;border-radius:999px;padding:1px 7px}}
.sp-chip-w{{color:#8a4a07;background:#fdf1e6}}
.sp-fill{{flex:1;min-height:0;overflow:auto;scrollbar-width:thin}}
.sp-t{{width:100%;border-collapse:collapse;font-size:calc(12px*var(--k));font-variant-numeric:tabular-nums;table-layout:fixed}}
.sp-t th{{position:sticky;top:0;background:#fff;padding:calc(4px*var(--k)) 6px;text-align:right;font-size:calc(9.5px*var(--k));text-transform:uppercase;letter-spacing:.2px;color:var(--sp-mut);font-weight:700;border-bottom:2px solid var(--sp-line);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;z-index:1}}
.sp-t th:first-child,.sp-t td:first-child{{text-align:left}}
.sp-t td{{text-align:right;padding:calc(6px*var(--k)) 6px;border-bottom:1px solid var(--sp-line);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;vertical-align:top}}
.sp-t td:first-child{{font-weight:600}}
.sp-t tbody tr:nth-child(even){{background:#f8f9fc}}
.sp-t tbody tr:hover{{background:#eef1fb}}
.sp-t small{{display:block;font-size:calc(9.5px*var(--k));font-weight:400;color:var(--sp-mut);overflow:hidden;text-overflow:ellipsis}}
.sp-t td.sp-good{{color:var(--c-ok);font-weight:700}}.sp-t td.sp-bad{{color:var(--c-bad);font-weight:700}}
.sp-inv{{font-weight:600;background:linear-gradient(90deg,var(--c-meta),var(--c-meta)) no-repeat right bottom 3px/var(--w) 3px}}
.sp-inv-g{{background-image:linear-gradient(90deg,var(--c-google),var(--c-google))}}
.sp-none{{text-align:center!important;color:var(--sp-mut)}}
.sp-legnote{{font-size:calc(9.5px*var(--k));color:var(--sp-mut);margin:6px 0 0;flex:none}}
.sp-legnote b{{color:var(--c-ok)}}.sp-legnote b.bad{{color:var(--c-bad)}}
.sp-empty{{padding:16px;text-align:center;color:var(--sp-mut);font-size:calc(11.5px*var(--k));border:1px dashed var(--sp-line);border-radius:10px;background:#fafbfe;margin-top:4px}}
.sp-orig{{display:flex;flex-direction:column;gap:calc(12px*var(--k));flex:1;min-height:0;justify-content:center}}
.sp-ob{{display:flex;height:calc(34px*var(--k));border-radius:9px;overflow:hidden;background:#eef1f8;gap:2px}}
.sp-ob div{{display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:calc(13px*var(--k));min-width:4px}}
.sp-ol{{display:grid;grid-template-columns:auto 1fr auto auto;gap:calc(8px*var(--k)) 10px;font-size:calc(13px*var(--k));align-items:center}}
.sp-dot{{display:inline-block;width:calc(11px*var(--k));height:calc(11px*var(--k));border-radius:3px}}
.sp-ol-l{{font-weight:600;min-width:0}}.sp-ol-d{{font-size:calc(10px*var(--k));font-weight:400;color:var(--sp-mut)}}
.sp-ol-p{{font-size:calc(11px*var(--k));color:var(--sp-mut);font-variant-numeric:tabular-nums;text-align:right}}
.sp-n{{font-family:Quicksand,"Open Sans",sans-serif;font-weight:700;font-variant-numeric:tabular-nums;font-size:calc(19px*var(--k));text-align:right}}
.sp-hr{{grid-column:1/-1;border-top:1px solid var(--sp-line);margin:2px 0}}
.sp-ol .sp-n.sp-tot{{color:var(--c-rd)}}
.sp-bars{{display:flex;flex-direction:column;gap:calc(6px*var(--k))}}
.sp-bar{{display:grid;grid-template-columns:minmax(0,42%) 1fr calc(30px*var(--k));align-items:center;gap:8px;font-size:calc(11.5px*var(--k))}}
.sp-bar-l{{text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.sp-bar-t{{height:calc(20px*var(--k));background:#f6f7fb;border-radius:4px;overflow:hidden}}
.sp-bar-t i{{display:block;height:100%;background:var(--c-rd);opacity:.6;border-radius:4px}}
.sp-bar.sp-top .sp-bar-t i{{opacity:1}}
.sp-bar b{{font-variant-numeric:tabular-nums}}
.sp-foot{{font-size:calc(9.5px*var(--k));color:var(--sp-mut);padding:0 max(12px,env(safe-area-inset-left)) 8px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}}
/* celular e telas estreitas: uma coluna, rolagem normal */
@media (max-width:759px){{
  :root{{--k:1}}
  .sp-body{{display:flex;flex-direction:column}}
  .sp-row{{grid-template-columns:minmax(0,1fr)}}
  .sp-kpis{{grid-template-columns:repeat(2,minmax(0,1fr))}}
  .sp-kpis .sp-kpi:last-child{{grid-column:1/-1}}
  .sp-head p,.sp-clock-s span.sp-long{{display:none}}
  .sp-head{{gap:10px}} .sp-logo{{width:84px;height:30px}} .sp-head-txt{{padding-left:10px}}
  .sp-fill{{overflow:visible}}
  .sp-spark{{display:none}}
  .sp-sec-h{{flex-wrap:wrap}} .sp-sec h2{{white-space:normal}}
  .sp-t,.sp-t tbody,.sp-t tr{{display:block}} .sp-t colgroup,.sp-t thead{{display:none}}
  .sp-t tr{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px 10px;padding:10px 2px;border-bottom:1px solid var(--sp-line)}}
  .sp-t tbody tr:nth-child(even){{background:transparent}}
  .sp-t td{{display:block;border:0;padding:0;text-align:left;white-space:normal}}
  .sp-t td:first-child{{grid-column:1/-1;font-size:14px}}
  .sp-t td[data-l]::before{{content:attr(data-l);display:block;font-size:10px;text-transform:uppercase;letter-spacing:.3px;color:var(--sp-mut);font-weight:700}}
  .sp-inv{{background-position:left bottom 0}}
  .sp-bar{{grid-template-columns:minmax(0,45%) 1fr 26px}}
}}
</style>
</head>
<body>
<div class="sp" id="painel">
  <header class="sp-head">
    <span class="sp-logo" role="img" aria-label="SISPRO"></span>
    <div class="sp-head-txt">
      <h1>Painel de Inbound</h1>
      <p>Meta Ads · Google Ads · RD Station · mês corrente · atualiza a cada 30 min, 8h30–17h30</p>
    </div>
    <div class="sp-clock"><div class="sp-clock-h" id="sp-hora">{now.strftime('%H:%M')}</div>
      <div class="sp-clock-s"><span class="sp-live"></span>dados de {E(dados_em[-5:] if dados_em else now.strftime('%H:%M'))}<span class="sp-long" id="sp-prox"></span></div></div>
  </header>
  <main class="sp-body">
    <section class="sp-kpis" aria-label="Resumo do mês">{kpis}</section>
    <div class="sp-row sp-rowA">
      <section class="sp-sec">
        <div class="sp-sec-h"><span class="sp-tag">Meta Ads</span><h2>Campanhas ativas</h2><span class="sp-sec-n">acumulado {chip(mc)}</span></div>
        <div class="sp-fill">{meta_tab}</div>
        <p class="sp-legnote">Custo por resultado comparado com campanhas do mesmo tipo: <b>●</b> abaixo da média · <b class="bad">●</b> 30%+ acima</p>
      </section>
      <section class="sp-sec sp-s-rd">
        <div class="sp-sec-h"><span class="sp-tag r">RD Station</span><h2>Origem dos leads</h2><span class="sp-sec-n">mês {chip(rd)}</span></div>
        <div class="sp-orig">{origem}</div>
      </section>
    </div>
    <div class="sp-row sp-rowB">
      <section class="sp-sec sp-s-google">
        <div class="sp-sec-h"><span class="sp-tag g">Google Ads</span><h2>Campanhas ativas</h2><span class="sp-sec-n">acumulado {chip(gc)}</span></div>
        <div class="sp-fill">{google_tab}</div>
      </section>
      <section class="sp-sec sp-s-rd">
        <div class="sp-sec-h"><span class="sp-tag r">RD Station</span><h2>Conversões por página</h2><span class="sp-sec-n">{rd_per} {chip(rd)}</span></div>
        <div class="sp-fill">{rd_bars}</div>
      </section>
    </div>
  </main>
  <footer class="sp-foot"><span>Grupo SISPRO · Marketing</span><span>Página gerada em {now.strftime('%d/%m/%Y às %H:%M')} (Brasília)</span></footer>
</div>
<script>
(function(){{
  var pad=function(n){{return String(n).padStart(2,'0')}};
  function agoraBR(){{ var d=new Date(); return new Date(d.getTime()+(d.getTimezoneOffset()-180)*60000); }}
  function prox(d){{
    var m=d.getHours()*60+d.getMinutes(), dow=d.getDay();
    if(dow>0&&dow<6) for(var t=510;t<=1050;t+=30) if(t>m) return pad(Math.floor(t/60))+'h'+pad(t%60);
    return null;
  }}
  function tick(){{
    var d=agoraBR(); document.getElementById('sp-hora').textContent=pad(d.getHours())+':'+pad(d.getMinutes());
    var p=prox(d); document.getElementById('sp-prox').textContent=p?' · próxima: '+p:' · próxima: dia útil, 08h30';
  }}
  tick(); setInterval(tick,20000);
  /* tela cheia em monitores: tudo cabe sem rolagem */
  function fit(){{
    var el=document.getElementById('painel'), W=window.innerWidth, H=window.innerHeight;
    if(W<760){{ el.style.height=''; document.documentElement.style.setProperty('--k',1); return; }}
    var k=Math.min(Math.max(Math.min(W/1280,H/720),0.85),2.4);
    document.documentElement.style.setProperty('--k',k.toFixed(3));
    el.style.height=H+'px';
  }}
  fit(); window.addEventListener('resize',fit);
  /* recarrega sozinho depois de cada atualização (dias úteis, 8h30–17h30) */
  var d=agoraBR(), m=d.getHours()*60+d.getMinutes(), alvo=null;
  if(d.getDay()>0&&d.getDay()<6) for(var t=510;t<=1050;t+=30) if(t+10>m){{ alvo=t+10; break; }}
  var ms=alvo?(alvo-m)*60000:3*3600000;
  setTimeout(function(){{ location.reload(); }}, Math.max(ms,60000));
}})();
</script>
</body>
</html>
"""
with open(out, "w", encoding="utf-8") as f:
    f.write(page)
print("ok painel gerado")
