"""Google Ads -> data/google_campanhas.json e data/google_mes.json

Autenticação por conta de serviço (Google Cloud), modelo em vigor desde set/2026:
o acesso à API é do projeto do Cloud e não usa mais developer token nem conta administradora.
A conta de serviço precisa estar adicionada como usuário (somente leitura) na conta SISPRO do Google Ads.
"""
import os, tempfile
from google.ads.googleads.client import GoogleAdsClient
from comum import gravar, exigir, r2

(sa_json,) = exigir("GOOGLE_ADS_SA_JSON")
customer = (os.environ.get("GOOGLE_ADS_CUSTOMER_ID") or "9362103186").replace("-", "")

with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
    f.write(sa_json)
    chave = f.name
try:
    cfg = {"json_key_file_path": chave, "use_proto_plus": True}
    if os.environ.get("GOOGLE_ADS_DEVELOPER_TOKEN"):  # opcional; ignorado pela API desde set/2026
        cfg["developer_token"] = os.environ["GOOGLE_ADS_DEVELOPER_TOKEN"]
    if os.environ.get("GOOGLE_ADS_LOGIN_CUSTOMER_ID"):  # só se o acesso for via conta administradora
        cfg["login_customer_id"] = os.environ["GOOGLE_ADS_LOGIN_CUSTOMER_ID"].replace("-", "")
    ga = GoogleAdsClient.load_from_dict(cfg).get_service("GoogleAdsService")

    def q(query):
        for batch in ga.search_stream(customer_id=customer, query=query):
            yield from batch.results

    nome = next(q("SELECT customer.descriptive_name FROM customer")).customer.descriptive_name
    conta = f"{nome} ({customer})"

    TIPO = {"SEARCH": "Pesquisa", "PERFORMANCE_MAX": "Performance Max", "DISPLAY": "Display",
            "VIDEO": "YouTube", "DEMAND_GEN": "Demand Gen"}
    camp = []
    for r in q("""SELECT campaign.id, campaign.name, campaign.advertising_channel_type,
                    metrics.cost_micros, metrics.impressions, metrics.clicks, metrics.ctr,
                    metrics.average_cpc, metrics.conversions
                  FROM campaign
                  WHERE campaign.status = 'ENABLED' AND campaign.serving_status = 'SERVING'"""):
        inv = r2(r.metrics.cost_micros / 1e6)
        conv = round(r.metrics.conversions, 1)
        tipo = r.campaign.advertising_channel_type.name
        camp.append({"id": str(r.campaign.id), "campanha": r.campaign.name, "tipo": TIPO.get(tipo, tipo),
                     "investimento": inv, "impressoes": int(r.metrics.impressions),
                     "cliques": int(r.metrics.clicks), "ctr": r2(r.metrics.ctr * 100),
                     "cpc": r2(r.metrics.average_cpc / 1e6), "conversoes": conv,
                     "custo_conversao": r2(inv / conv) if conv else None})
    gravar("google_campanhas.json", camp, conta)

    mes = []
    for r in q("""SELECT segments.date, metrics.cost_micros, metrics.clicks, metrics.conversions
                  FROM customer WHERE segments.date DURING THIS_MONTH"""):
        mes.append({"dia": r.segments.date, "investimento": r2(r.metrics.cost_micros / 1e6),
                    "cliques": int(r.metrics.clicks), "conversoes": round(r.metrics.conversions, 1)})
    mes.sort(key=lambda x: x["dia"])
    gravar("google_mes.json", mes, conta)
finally:
    os.unlink(chave)
