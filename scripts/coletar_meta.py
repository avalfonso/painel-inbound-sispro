"""Meta Ads -> data/meta_campanhas.json e data/meta_mes.json (Graph API, só leitura)"""
import json, os, requests
from comum import gravar, exigir, r2

(token,) = exigir("META_ACCESS_TOKEN")
conta_id = os.environ.get("META_AD_ACCOUNT_ID") or "1766040697002047"
base = "https://graph.facebook.com/" + (os.environ.get("META_API_VERSION") or "v24.0")


def get(path, **params):
    params["access_token"] = token
    url, out = f"{base}/{path}", []
    while url:
        r = requests.get(url, params=params, timeout=60)
        if r.status_code != 200:
            err = r.json().get("error", {}) if r.headers.get("content-type", "").startswith("application/json") else {}
            raise RuntimeError(f"Meta API {r.status_code}: {err.get('message', '')[:200]}")
        j = r.json()
        out += j.get("data", [])
        url, params = j.get("paging", {}).get("next"), {}
    return out


def acao(lista, *tipos):
    d = {a.get("action_type"): float(a.get("value") or 0) for a in (lista or [])}
    for t in tipos:
        if t in d:
            return d[t]
    return 0.0


LEAD = ("lead", "offsite_conversion.fb_pixel_lead", "onsite_conversion.lead_grouped")
OBJ = {"OUTCOME_LEADS": "Leads", "OUTCOME_TRAFFIC": "Tráfego", "OUTCOME_ENGAGEMENT": "Engajamento",
       "OUTCOME_AWARENESS": "Reconhecimento", "OUTCOME_SALES": "Vendas", "OUTCOME_APP_PROMOTION": "Promoção de app",
       "LINK_CLICKS": "Tráfego", "LEAD_GENERATION": "Leads", "CONVERSIONS": "Vendas", "POST_ENGAGEMENT": "Engajamento",
       "PAGE_LIKES": "Engajamento", "REACH": "Reconhecimento", "BRAND_AWARENESS": "Reconhecimento",
       "VIDEO_VIEWS": "Engajamento", "MESSAGES": "Engajamento", "APP_INSTALLS": "Promoção de app"}
IND = {"offsite_conversion.fb_pixel_lead": "Leads no site", "onsite_conversion.lead_grouped": "Leads (formulário)",
       "lead": "Leads", "omni_landing_page_view": "Visualizações da LP", "landing_page_view": "Visualizações da LP",
       "link_click": "Cliques no link", "reach": "Alcance", "post_engagement": "Engajamentos",
       "omni_purchase": "Compras", "thruplay": "ThruPlays"}

nome_conta = requests.get(f"{base}/act_{conta_id}", params={"fields": "name", "access_token": token},
                          timeout=60).json().get("name", "SISPRO Ads")
conta = f"{nome_conta} ({conta_id})"

inicio = {c["id"]: (c.get("start_time") or "")[:10]
          for c in get(f"act_{conta_id}/campaigns", fields="id,start_time", limit=200,
                       effective_status=json.dumps(["ACTIVE"]))}

campos = ["campaign_id", "campaign_name", "objective", "spend", "impressions", "reach", "ctr",
          "inline_link_clicks", "cost_per_inline_link_click", "actions"]
filtro = json.dumps([{"field": "campaign.effective_status", "operator": "IN", "value": ["ACTIVE"]}])
try:
    ins = get(f"act_{conta_id}/insights", level="campaign", date_preset="maximum", limit=200,
              filtering=filtro, fields=",".join(campos + ["results", "cost_per_result"]))
    com_results = True
except RuntimeError:
    ins = get(f"act_{conta_id}/insights", level="campaign", date_preset="maximum", limit=200,
              filtering=filtro, fields=",".join(campos))
    com_results = False

rows = []
for c in ins:
    inv = r2(c.get("spend"))
    res, tipo = None, None
    if com_results and c.get("results"):
        r0 = c["results"][0] if isinstance(c["results"], list) else c["results"]
        vals = r0.get("values") or []
        res = float(vals[0].get("value") or 0) if vals else None
        ind = (r0.get("indicator") or "").split(":")[-1]
        tipo = IND.get(ind, ind.replace("_", " ").replace(".", " "))
    if res is None:  # sem o campo results: deduz pelo objetivo
        if c.get("objective") == "OUTCOME_LEADS":
            res, tipo = acao(c.get("actions"), *LEAD), "Leads"
        elif c.get("objective") == "OUTCOME_TRAFFIC":
            res, tipo = acao(c.get("actions"), "omni_landing_page_view", "landing_page_view"), "Visualizações da LP"
        else:
            res, tipo = float(c.get("inline_link_clicks") or 0), "Cliques no link"
    rows.append({"id": c.get("campaign_id"), "campanha": c.get("campaign_name"),
                 "objetivo": OBJ.get(c.get("objective"), c.get("objective") or "—"),
                 "inicio": inicio.get(c.get("campaign_id")) or None,
                 "ctr": r2(c.get("ctr")) if c.get("ctr") else None,
                 "investimento": inv, "impressoes": int(c.get("impressions") or 0),
                 "alcance": int(c.get("reach") or 0), "cliques_link": int(c.get("inline_link_clicks") or 0),
                 "cpc": r2(c.get("cost_per_inline_link_click")) if c.get("cost_per_inline_link_click") else None,
                 "resultados": int(res), "tipo_resultado": tipo,
                 "custo_resultado": r2(inv / res) if res else None})
gravar("meta_campanhas.json", rows, conta)

dias = get(f"act_{conta_id}/insights", date_preset="this_month", time_increment=1,
           fields="spend,inline_link_clicks,actions", limit=100)
mes = [{"dia": d["date_start"], "investimento": r2(d.get("spend")),
        "cliques_link": int(d.get("inline_link_clicks") or 0),
        "leads": int(acao(d.get("actions"), *LEAD))} for d in dias]
mes.sort(key=lambda x: x["dia"])
gravar("meta_mes.json", mes, conta)
