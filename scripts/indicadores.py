#!/usr/bin/env python3
"""Indicadores do Marketing (SISPRO e CTD): lê Google Ads, Meta Ads e RD Station e gera um HTML único.

Uso: python3 indicadores.py <saida.html>
O HTML sai com dados pessoais de leads: precisa ser criptografado (StatiCrypt) antes de publicar.
Nada aqui imprime dado de negócio nem dado pessoal, porque os logs do repositório são públicos.
Cada fonte roda isolada: se uma falhar, a página sai com as outras.
"""
import base64, calendar, collections, datetime, json, os, re, subprocess, sys, tempfile, threading, time
import requests
from zoneinfo import ZoneInfo

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PASTA = os.path.join(RAIZ, "indicadores")
AGORA = datetime.datetime.now(ZoneInfo("America/Sao_Paulo"))
HOJE = AGORA.date()
env = lambda n: (os.environ.get(n) or "").strip()

EMPRESAS = {
    "s": {"nome": "SISPRO", "google": env("GOOGLE_ADS_CUSTOMER_ID") or "9362103186",
          "meta": env("META_AD_ACCOUNT_ID") or "1766040697002047", "rd_base": "213314", "rd_opp": "213318",
          "rd_qual": "213316", "ga": "340250197",
          "rd_desde": "2026-10-01", "rd_token": "rd_token.enc", "rd_env": "RD_REFRESH_TOKEN"},
    "c": {"nome": "CTD", "google": env("GOOGLE_ADS_CUSTOMER_ID_CTD") or "5247295482",
          "meta": env("META_AD_ACCOUNT_ID_CTD") or "834272511915383", "rd_base": "1380936", "rd_opp": "1380940",
          "rd_qual": "1380938", "ga": "546043159",
          "rd_desde": "", "rd_token": "rd_token_ctd.enc", "rd_env": "RD_REFRESH_TOKEN_CTD"},
}


def menos_meses(d, n):
    m = d.year * 12 + d.month - 1 - n
    return datetime.date(m // 12, m % 12 + 1, min(d.day, calendar.monthrange(m // 12, m % 12 + 1)[1]))


# desde dez/2024 (o filtro começa em jan/2025), no limite de 36 meses que o Meta guarda
INICIO = max(menos_meses(HOJE.replace(day=1), 36), min(menos_meses(HOJE.replace(day=1), 24), datetime.date(2024, 12, 1)))
MES = HOJE.replace(day=1)
MES_ANT = menos_meses(MES, 1)
UM_ANO = (HOJE - datetime.timedelta(days=366)).isoformat()


def nome_campanha(n):
    n = re.sub(r"\[(AM|Duo|DUO|AA)\]|\(C\)|[🟠🟢]", "", n)
    n = re.sub(r"\[([^\]]+)\]", r"\1 ", n)
    n = re.sub(r"\s*\|\s*", " ", n).replace(" - ", " ")
    n = re.sub(r"\b\d{2}/\d{2}\b|\bNov-Dez \d{4}\b", "", n)
    n = re.sub(r"\bsearch\b", "Pesquisa", n, flags=re.I)
    n = re.sub(r"\bpmax\b", "PMax", n, flags=re.I)
    n = re.sub(r"\bdemand gen\b", "Demand Gen", n, flags=re.I)
    return re.sub(r"\s+", " ", n).strip(" -")


class Campanhas:
    """Junta campanha por dia: [dia, investimento, impressões, cliques, conversões]."""
    def __init__(self):
        self.c = {}

    def soma(self, emp, canal, cid, nome, situacao, dia, inv, imp, cli, conv):
        x = self.c.setdefault((emp, canal, cid), {"empresa": emp, "canal": canal, "campanha": nome_campanha(nome),
                                                  "situacao": situacao, "d": {}})
        q = x["d"].setdefault(dia, [0, 0, 0, 0])
        for i, v in enumerate((inv, imp, cli, conv)):
            q[i] += v

    def lista(self):
        out = []
        for x in self.c.values():
            d = [[k, round(v[0], 2), v[1], v[2], round(v[3], 2)] for k, v in sorted(x["d"].items())]
            out.append({**x, "d": d})
        return out


# ---------- Google Ads ----------
def google(emp, camp):
    from google.ads.googleads.client import GoogleAdsClient
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        f.write(env("GOOGLE_ADS_SA_JSON"))
    try:
        cfg = {"json_key_file_path": f.name, "use_proto_plus": True}
        if env("GOOGLE_ADS_DEVELOPER_TOKEN"):
            cfg["developer_token"] = env("GOOGLE_ADS_DEVELOPER_TOKEN")
        if env("GOOGLE_ADS_LOGIN_CUSTOMER_ID"):
            cfg["login_customer_id"] = env("GOOGLE_ADS_LOGIN_CUSTOMER_ID").replace("-", "")
        ga = GoogleAdsClient.load_from_dict(cfg).get_service("GoogleAdsService")
        linhas = []
        for lote in ga.search_stream(customer_id=emp["google"].replace("-", ""), query=f"""
                SELECT segments.date, campaign.id, campaign.name, campaign.status, campaign.serving_status,
                       metrics.cost_micros, metrics.impressions, metrics.clicks, metrics.conversions
                FROM campaign
                WHERE segments.date BETWEEN '{INICIO}' AND '{HOJE}' AND metrics.impressions > 0"""):
            linhas += lote.results
        for r in linhas:
            st, sv = r.campaign.status.name, r.campaign.serving_status.name
            sit = "Ativa" if st == "ENABLED" and sv == "SERVING" else "Pausada" if st == "PAUSED" else "Encerrada"
            camp.soma(emp["nome"], "Google Ads", str(r.campaign.id), r.campaign.name, sit, r.segments.date,
                      r.metrics.cost_micros / 1e6, int(r.metrics.impressions), int(r.metrics.clicks),
                      float(r.metrics.conversions))
    finally:
        os.unlink(f.name)


# ---------- Meta Ads ----------
def meta(emp, camp):
    base = "https://graph.facebook.com/" + (env("META_API_VERSION") or "v24.0")

    def ler(caminho, **p):
        url, out = f"{base}/{caminho}", []
        p["access_token"] = env("META_ACCESS_TOKEN")
        while url:
            r = requests.get(url, params=p, timeout=90)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            j = r.json()
            out += j.get("data", [])
            url, p = j.get("paging", {}).get("next"), {}
        return out

    sit = {c["id"]: c.get("effective_status") for c in ler(f"act_{emp['meta']}/campaigns", fields="id,effective_status", limit=200)}
    linhas, a = [], INICIO
    while a <= HOJE:                                # em pedaços, para a API não recusar pelo tamanho
        b = min(a + datetime.timedelta(days=89), HOJE)
        linhas += ler(f"act_{emp['meta']}/insights", level="campaign", time_increment=1, limit=500,
                      time_range=json.dumps({"since": str(a), "until": str(b)}),
                      fields="campaign_id,campaign_name,spend,impressions,actions")
        a = b + datetime.timedelta(days=1)
    for x in linhas:
        ac = {y["action_type"]: float(y.get("value") or 0) for y in x.get("actions") or []}
        camp.soma(emp["nome"], "Meta Ads", x["campaign_id"], x["campaign_name"],
                  "Ativa" if sit.get(x["campaign_id"]) == "ACTIVE" else "Pausada", x["date_start"],
                  float(x.get("spend") or 0), int(x.get("impressions") or 0), int(ac.get("link_click", 0)), ac.get("lead", 0))


# ---------- RD Station ----------
class RD:
    API = "https://api.rd.services"

    def __init__(self, emp):
        cid, seg = env("RD_CLIENT_ID"), env("RD_CLIENT_SECRET")
        rt = env(emp["rd_env"])
        arq = os.path.join(RAIZ, "inicial", emp["rd_token"])
        if not rt and os.path.exists(arq):
            rt = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "600000", "-a", "-A",
                                 "-pass", "env:RD_CLIENT_SECRET", "-in", arq], capture_output=True, text=True, check=True).stdout.strip()
        if not (cid and seg and rt):
            raise RuntimeError("sem acesso cadastrado")
        r = requests.post(f"{self.API}/auth/token?token_by=refresh_token", timeout=60,
                          json={"client_id": cid, "client_secret": seg, "refresh_token": rt})
        if r.status_code != 200:
            raise RuntimeError(f"renovação de acesso: HTTP {r.status_code}")
        self.s = requests.Session()
        self.s.headers["Authorization"] = "Bearer " + r.json()["access_token"]
        self.ultima, self.usadas = 0.0, 0

    def ler(self, caminho, **p):
        for tentativa in range(4):
            espera = self.ultima + 0.6 - time.time()  # até 100 por minuto; o limite da conta é 120
            if espera > 0:
                time.sleep(espera)
            self.ultima = time.time()
            self.usadas += 1
            r = self.s.get(f"{self.API}/platform/{caminho}", params=p, timeout=90)
            if r.status_code == 200:
                return r.json()
            if r.status_code not in (429, 500, 502, 503, 504) or tentativa == 3:
                raise RuntimeError(f"HTTP {r.status_code}")
            time.sleep(20 if r.status_code == 429 else 4)

    def contatos(self, seg, ate, teto=20):
        out = []
        for pg in range(1, teto + 1):
            l = self.ler(f"segmentations/{seg}/contacts", page=pg, page_size=125, order="last_conversion_date:desc").get("contacts", [])
            out += [{k: c.get(k) for k in ("uuid", "name", "email", "created_at", "last_conversion_date")} for c in l]
            if len(l) < 125 or (l[-1].get("last_conversion_date") or "")[:10] < ate:
                break
        return out


def enxuga(ev):
    """Tira do evento o que a página não mostra (o rastro de navegação completo é enorme)."""
    p = ev.get("payload") or {}
    t = p.get("traffic_source")
    if t:
        try:
            b = str(t).replace("encoded_", "").replace("-", "+").replace("_", "/")
            j = json.loads(base64.b64decode(b + "=" * (-len(b) % 4)))
            p["traffic_source"] = "encoded_" + base64.b64encode(json.dumps(
                {"current_session": {"value": j["current_session"]["value"]}}).encode()).decode()
        except Exception:
            p.pop("traffic_source", None)
    return {"event_type": ev.get("event_type"), "event_identifier": ev.get("event_identifier"),
            "event_timestamp": ev.get("event_timestamp"), "payload": p}


# ---------- Funil do RD (visitantes, leads, qualificados, oportunidades) ----------
# O plano do RD não libera o funil pronto pela API. Os meses fechados foram copiados da tela do RD (segredo
# FUNIL_HISTORICO). Dali em diante o robô conta: visitantes no Google Analytics (a mesma fonte que o RD usa) e o
# resto no próprio RD, guardando quem passou por cada etapa, porque o RD não informa a data da qualificação.
def funil_historico(emp):
    h = json.loads(env("FUNIL_HISTORICO") or "{}")
    if not h:
        return {}, "", {}
    a, m = map(int, h["de"].split("-"))
    meses = {f"{a + (m - 1 + i) // 12}-{(m - 1 + i) % 12 + 1:02d}": v for i, v in enumerate(h[emp["nome"]])}
    return meses, h["ate"], {h["ate"][:7]: h["dias"][emp["nome"]]}


def visitantes(emp, periodos):
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account
    s = AuthorizedSession(service_account.Credentials.from_service_account_info(
        json.loads(env("GOOGLE_ADS_SA_JSON")), scopes=["https://www.googleapis.com/auth/analytics.readonly"]))
    out = {}
    for k, (a, b) in periodos.items():
        r = s.post(f"https://analyticsdata.googleapis.com/v1beta/properties/{emp['ga']}:runReport", timeout=60,
                   json={"dateRanges": [{"startDate": str(a), "endDate": str(b)}], "metrics": [{"name": "activeUsers"}]})
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        l = r.json().get("rows") or []
        out[k] = int(l[0]["metricValues"][0]["value"]) if l else 0
    return out


def funil(emp, conta, base, fichas, api, eventos, st):
    meses, ate, curva = funil_historico(emp)
    novo = not st.get("q")
    for k in ("l", "q", "o", "m"):
        st.setdefault(k, {})
    atual, lim = str(HOJE)[:7], str(menos_meses(MES, 2))[:7]
    dia = lambda e: (e.get("event_timestamp") or "")[:10]

    # leads: quem converteu no mês, no primeiro dia em que isso aconteceu
    def lead(u, d):
        if d[:7] >= lim:
            m = st["l"].setdefault(d[:7], {})
            m[u] = min(m.get(u, d), d)
    for c in base:
        lead(c["uuid"], (c["last_conversion_date"] or "")[:10])
    for u, g in fichas.items():
        for e in g["conversoes"]:
            lead(u, dia(e))

    # oportunidades: a data vem do próprio RD
    for c in api.contatos(emp["rd_opp"], "", 40):
        g = st["o"].get(c["uuid"])
        if not g or g["lc"] != c["last_conversion_date"]:
            d = {dia(e) for e in eventos(c["uuid"], "OPPORTUNITY")} | set(g["d"] if g else [])
            st["o"][c["uuid"]] = {"lc": c["last_conversion_date"], "d": sorted(x for x in d if x)[-12:]}
    for u, g in fichas.items():
        d = {dia(e) for e in g["oportunidades"] if dia(e)}
        if d:
            o = st["o"].setdefault(u, {"lc": None, "d": []})
            o["d"] = sorted(d | set(o["d"]))[-12:]

    # qualificados: vale o dia em que o robô viu o contato entrar na etapa
    for c in api.contatos(emp["rd_qual"], "", 80):
        if c["uuid"] not in st["q"]:
            lc = (c["last_conversion_date"] or "")[:10]
            st["q"][c["uuid"]] = str(HOJE) if not novo else lc if not ate and lc[:7] == atual else ""

    def dias(k, m):
        if k == "l":
            return list(st["l"].get(m, {}).values())
        if k == "q":
            return [d for d in st["q"].values() if d[:7] == m]
        return [min(x) for x in ([d for d in g["d"] if d[:7] == m] for g in st["o"].values()) if x]

    def conta_mes(m, dia_ate=31):
        out = []
        for i, k in enumerate("lqo"):
            if m in meses:
                n = curva[m][i][min(dia_ate, int(ate[8:])) - 1] if m in curva and dia_ate < 31 else meses[m][i + 1]
                n += sum(ate < d and int(d[8:]) <= dia_ate for d in dias(k, m)) if m == ate[:7] else 0
            else:
                n = sum(int(d[8:]) <= dia_ate for d in dias(k, m))
            out.append(n)
        return out

    ant = str(MES_ANT)[:7]
    fim_ant = calendar.monthrange(MES_ANT.year, MES_ANT.month)[1]
    corte = HOJE.day if HOJE.day < fim_ant else 31
    # meses que o robô viu fechar: grava o total, para não depender das listas depois
    aberto = [m for m in {*st["l"], ate[:7], atual} if m and m >= ate[:7] and lim <= m <= atual]
    per = {"agora": (MES, HOJE), "antes": (MES_ANT, MES_ANT.replace(day=min(HOJE.day, fim_ant)))}
    for m in aberto:
        a = datetime.date.fromisoformat(m + "-01")
        if m != atual:
            per[m] = (a, a.replace(day=calendar.monthrange(a.year, a.month)[1]))
    try:
        vis = visitantes(emp, per)
    except Exception as e:
        print(f"{emp['nome']} visitantes: falhou ({type(e).__name__}{' ' + str(e) if isinstance(e, RuntimeError) else ''})")
        vis = {k: (st["m"].get(k) or [None])[0] for k in per}
        vis["agora"] = (st["m"].get(atual) or [None])[0]
    if corte == 31 and ant in meses and vis["antes"]:
        print(f"{emp['nome']} visitantes do mês anterior batem com o RD: {abs(vis['antes'] / meses[ant][0] - 1) < .05}")
    for m in aberto:
        st["m"][m] = [vis["agora"] if m == atual else vis[m]] + conta_mes(m)
    st["l"] = {m: v for m, v in st["l"].items() if m >= lim}
    tudo = {**meses, **{m: v for m, v in st["m"].items() if m >= ate[:7]}}
    conta["fun"] = {"meses": tudo, "atual": atual, "antes": [vis["antes"]] + conta_mes(ant, corte)}
    print(f"{emp['nome']} funil: ok")


def rd(emp, conta, hist, guardado, limite, passos):
    api = RD(emp)
    pags = lambda a: api.ler("analytics/conversions", start_date=str(a), end_date=str(HOJE))
    lista = lambda r: r if isinstance(r, list) else r.get("events", [])
    eventos = lambda u, t: [enxuga(e) for e in lista(api.ler(f"contacts/{u}/events", event_type=t, order="created_at:desc"))]
    try:
        conta["pags"] = {"mes": pags(MES), "d30": pags(HOJE - datetime.timedelta(days=29))}
    except Exception as e:
        print(f"{emp['nome']} RD páginas: {e}")

    # contagem por dia (todo o histórico) e lista de leads (um ano)
    base = api.contatos(emp["rd_base"], max(str(INICIO), emp["rd_desde"]), 60)
    desde = max(str(INICIO), emp["rd_desde"])
    dias = collections.Counter((c["created_at"] or "")[:10] for c in {c["uuid"]: c for c in base}.values())
    hist["rd"][emp["nome"]] = {"desde": desde, "dias": {k: v for k, v in sorted(dias.items()) if k >= desde}}
    corte = max(UM_ANO, emp["rd_desde"])
    leads = [c for c in base if (c["last_conversion_date"] or "")[:10] >= corte]
    conta["leads"] = {"contacts": leads}

    # oportunidades: a data importa para quem já era da base antes deste mês
    try:
        lim = str(HOJE - datetime.timedelta(days=60))
        opp = [c for c in api.contatos(emp["rd_opp"], lim, 6) if (c["last_conversion_date"] or "")[:10] >= lim]
        conta["opp_datas"] = {c["uuid"]: eventos(c["uuid"], "OPPORTUNITY") for c in opp if (c["created_at"] or "")[:10] < str(MES)}
        conta["opp"] = {"contacts": opp}
    except Exception as e:
        print(f"{emp['nome']} RD oportunidades: {e}")

    # ficha de cada lead: só busca o que mudou, dos mais novos para os mais antigos, até o limite da rodada
    ontem, mes_atras = time.time() - 20 * 3600, str(HOJE - datetime.timedelta(days=30))
    novas = 0
    def precisa(c):
        g = guardado.get(c["uuid"])
        return not g or g["lc"] != c["last_conversion_date"] or (c["last_conversion_date"][:10] >= mes_atras and g["t"] < ontem)
    fila = [c for c in leads if precisa(c)]
    fila.sort(key=lambda c: c["uuid"] in guardado)   # primeiro quem ainda não tem ficha
    for c in fila:
        if novas * 4 >= limite:
            break
        u = c["uuid"]
        try:
            ficha = api.ler(f"contacts/{u}")
            guardado[u] = {"lc": c["last_conversion_date"], "t": time.time(),
                           "ficha": {k: v for k, v in ficha.items() if k not in ("links", "legal_bases")},
                           "funil": api.ler(f"contacts/{u}/funnels/default"),
                           "conversoes": eventos(u, "CONVERSION"), "oportunidades": eventos(u, "OPPORTUNITY")}
        except Exception as e:
            print(f"{emp['nome']} RD ficha: {e}")
            if "429" in str(e) or "401" in str(e):
                break
        novas += 1
    vivos = {c["uuid"] for c in leads}
    for u in [u for u in guardado if u not in vivos]:
        del guardado[u]
    conta["fichas"] = {u: {k: g[k] for k in ("ficha", "funil", "conversoes", "oportunidades")} for u, g in guardado.items()}
    try:
        funil(emp, conta, base, conta["fichas"], api, eventos, passos)
    except Exception as e:
        print(f"{emp['nome']} funil: falhou ({type(e).__name__}{' ' + str(e) if isinstance(e, RuntimeError) else ''})")
    print(f"{emp['nome']} RD: ok, {api.usadas} leituras, faltam {max(0, len(leads) - len(guardado))} fichas")


# ---------- guarda das fichas entre uma rodada e outra (sempre criptografada) ----------
def cripto(modo, entrada, saida):
    subprocess.run(["openssl", "enc", modo, "-aes-256-cbc", "-pbkdf2", "-iter", "600000", "-salt",
                    "-pass", "env:INDICADORES_SENHA", "-in", entrada, "-out", saida], check=True, capture_output=True)


def ler_guarda(arq):
    try:
        with tempfile.TemporaryDirectory() as t:
            cripto("-d", arq, t + "/g")
            return json.load(open(t + "/g", encoding="utf-8"))
    except Exception:
        return {}


def gravar_guarda(arq, g):
    os.makedirs(os.path.dirname(arq), exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        with open(t + "/g", "w", encoding="utf-8") as f:
            json.dump(g, f, ensure_ascii=False)
        cripto("-e", t + "/g", arq)


# ---------- montagem ----------
def resumo_google(camps):
    """Totais do mês até hoje e dos mesmos dias do mês anterior."""
    m, d = str(MES)[:7], str(HOJE)[8:]
    ma = str(MES_ANT)[:7]
    tot, lista, dias = [], [], collections.defaultdict(lambda: [0, 0])
    for e in EMPRESAS.values():
        t = dict.fromkeys(("investimento", "investimento_antes", "cliques", "conversoes", "conversoes_antes"), 0)
        for c in camps:
            if c["empresa"] != e["nome"] or c["canal"] != "Google Ads":
                continue
            at = [x for x in c["d"] if x[0][:7] == m]
            an = [x for x in c["d"] if x[0][:7] == ma and x[0][8:] <= d]
            t["investimento"] += sum(x[1] for x in at); t["cliques"] += sum(x[3] for x in at); t["conversoes"] += sum(x[4] for x in at)
            t["investimento_antes"] += sum(x[1] for x in an); t["conversoes_antes"] += sum(x[4] for x in an)
            if at:
                lista.append({"empresa": e["nome"], "campanha": c["campanha"], "situacao": c["situacao"],
                              **{k: round(sum(x[i] for x in at), 2) for i, k in enumerate(("investimento", "impressoes", "cliques", "conversoes"), 1)}})
            for x in at:
                dias[(e["nome"], x[0])][0] += x[1]; dias[(e["nome"], x[0])][1] += x[4]
        tot.append({"empresa": e["nome"], **{k: round(v, 2) for k, v in t.items()}})
    return {"mes": m, "ate": str(HOJE), "hora": AGORA.strftime("%Hh%M"), "totais": tot, "campanhas": lista,
            "dias": [{"empresa": k[0], "dia": k[1], "investimento": round(v[0], 2), "conversoes": round(v[1], 2)} for k, v in sorted(dias.items())]}


def resumo_meta(camps, nome):
    def dias(a, b):
        q = collections.defaultdict(lambda: [0, 0, 0])
        for c in camps:
            if c["empresa"] == nome and c["canal"] == "Meta Ads":
                for x in c["d"]:
                    if a <= x[0] <= b:
                        q[x[0]][0] += x[1]; q[x[0]][1] += x[3]; q[x[0]][2] += x[4]
        return [{"dia": k, "investimento": round(v[0], 2), "cliques": v[1], "leads": v[2]} for k, v in sorted(q.items())]
    lista = []
    for c in camps:
        at = [x for x in c["d"] if x[0] >= str(MES)]
        if c["empresa"] == nome and c["canal"] == "Meta Ads" and at:
            lista.append({"campanha": c["campanha"], "situacao": c["situacao"],
                          **{k: round(sum(x[i] for x in at), 2) for i, k in enumerate(("investimento", "impressoes", "cliques", "conversoes"), 1)}})
    return {"meta_dia": dias(str(MES), str(HOJE)), "meta_ant": dias(str(MES_ANT), str(MES - datetime.timedelta(days=1))), "meta_camp": lista}


def metas():
    return {k.strip(): int(v) for k, v in (p.split("=") for p in env("METAS_OPORTUNIDADES").split(";") if "=" in p)}


def pagina(dados):
    ler = lambda n: open(os.path.join(PASTA, n), encoding="utf-8").read()
    html = ler("pagina.html")
    def ativo(m):
        tipo = "image/png" if m[1].endswith("png") else "font/woff2"
        return f"data:{tipo};base64," + base64.b64encode(open(os.path.join(PASTA, "ativos", m[1]), "rb").read()).decode()
    html = re.sub(r"\{\{ativo:([\w.-]+)\}\}", ativo, html)
    nomes = "Janeiro Fevereiro Março Abril Maio Junho Julho Agosto Setembro Outubro Novembro Dezembro".split()
    ms = [m for m in (menos_meses(MES, i) for i in range(1, 37)) if m > INICIO]
    html = html.replace("{{meses}}", "".join(f'<option value="{str(x)[:7]}">{nomes[x.month - 1]} de {x.year}</option>' for x in ms))
    j = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return html.replace("{{adaptador}}", ler("adaptador.js").replace("{{dados}}", j))


def main(saida):
    hist = {"desde": str(INICIO), "ate": str(HOJE), "hora": AGORA.strftime("%Hh%M"), "campanhas": [], "rd": {}}
    contas, camp, ok = {k: {} for k in EMPRESAS}, Campanhas(), set()
    arq = os.path.join(RAIZ, "guarda", "fichas.enc")
    guarda = ler_guarda(arq)
    limite = int(env("RD_LIMITE_FICHAS") or 800)
    arq_funil = os.path.join(RAIZ, "guarda", "funil.enc")
    passos = ler_guarda(arq_funil)
    if not passos and env("FUNIL_COPIA"):   # se o GitHub descartou a guarda, usa a cópia trancada que fica no site
        try:
            r = requests.get(env("FUNIL_COPIA"), timeout=60)
            if r.status_code == 200:
                os.makedirs(os.path.dirname(arq_funil), exist_ok=True)
                open(arq_funil, "wb").write(r.content)
                passos = ler_guarda(arq_funil)
        except Exception as e:
            print(f"cópia do funil: {type(e).__name__}")

    def tenta(rotulo, f, *a):
        try:
            f(*a)
            ok.add(rotulo)
        except Exception as e:
            # só o tipo do erro: a mensagem pode trazer dado da conta
            print(f"{rotulo}: falhou ({type(e).__name__}{' ' + str(e) if isinstance(e, RuntimeError) else ''})")

    fios = []
    for k, e in EMPRESAS.items():
        g = guarda.setdefault(k, {})
        fios.append(threading.Thread(target=tenta, args=(f"{e['nome']} RD", rd, e, contas[k], hist, g, limite, passos.setdefault(k, {}))))
    for f in fios:
        f.start()
    for e in EMPRESAS.values():
        tenta(f"{e['nome']} Google", google, e, camp)
        tenta(f"{e['nome']} Meta", meta, e, camp)
    for f in fios:
        f.join()
    if not ok:
        raise SystemExit("nenhuma fonte respondeu; mantendo a versão publicada")
    hist["campanhas"] = camp.lista()
    for e in EMPRESAS.values():
        hist["rd"].setdefault(e["nome"], {"desde": "9999-12-31", "dias": {}})
    for k, e in EMPRESAS.items():
        if f"{e['nome']} Meta" in ok:
            contas[k].update(resumo_meta(hist["campanhas"], e["nome"]))
    dados = {"lido": AGORA.strftime("%d/%m às %Hh%M"), "metas": metas(), "hist": hist, "contas": contas,
             "fun": {e["nome"]: contas[k].pop("fun", None) for k, e in EMPRESAS.items()},
             "google": resumo_google(hist["campanhas"]), "falhas": sorted({f"{e['nome']} {f}" for e in EMPRESAS.values() for f in ("Google", "Meta", "RD")} - ok)}
    try:
        gravar_guarda(arq, guarda)
        gravar_guarda(arq_funil, passos)
    except Exception:
        print("não deu para guardar as fichas; a próxima rodada busca de novo")
    with open(saida, "w", encoding="utf-8") as f:
        f.write(pagina(dados))
    print("página gerada; fontes com falha:", len(dados["falhas"]))


if __name__ == "__main__":
    main(sys.argv[1])
