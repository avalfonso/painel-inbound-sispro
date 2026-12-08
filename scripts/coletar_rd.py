"""RD Station Marketing -> data/rd_conversoes.json (mês corrente, só leitura)"""
import os, subprocess, requests
from comum import gravar, exigir, agora_brasilia

cid, csec = exigir("RD_CLIENT_ID", "RD_CLIENT_SECRET")
rtok = os.environ.get("RD_REFRESH_TOKEN")
if not rtok:  # token guardado pelo workflow "RD Station - conectar", criptografado com RD_CLIENT_SECRET
    arq = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "inicial", "rd_token.enc")
    if not os.path.exists(arq):
        raise SystemExit("RD Station ainda não conectado (rode o workflow 'RD Station - conectar')")
    rtok = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "600000", "-a", "-A",
                           "-pass", "env:RD_CLIENT_SECRET", "-in", arq],
                          capture_output=True, text=True, check=True).stdout.strip()
API = "https://api.rd.services"

t = requests.post(f"{API}/auth/token?token_by=refresh_token",
                  json={"client_id": cid, "client_secret": csec, "refresh_token": rtok}, timeout=60)
if t.status_code != 200:
    raise SystemExit(f"RD Station: falha ao renovar acesso ({t.status_code})")
tok = t.json()["access_token"]

hoje = agora_brasilia().date()
ini, fim = hoje.replace(day=1).isoformat(), hoje.isoformat()
r = requests.get(f"{API}/platform/analytics/conversions",
                 params={"start_date": ini, "end_date": fim},
                 headers={"Authorization": f"Bearer {tok}"}, timeout=120)
if r.status_code != 200:
    raise SystemExit(f"RD Station analytics: erro {r.status_code}")

rows = []
for a in r.json().get("conversions", []):
    vis = int(float(a.get("visits_count") or 0))
    conv = int(float(a.get("conversion_count") or 0))
    if not vis and not conv:
        continue
    rows.append({"ativo": a.get("asset_identifier"), "tipo": a.get("assets_type") or a.get("asset_type"),
                 "visitas": vis, "conversoes": conv,
                 "taxa": round(conv / vis * 100, 2) if vis else None})
rows.sort(key=lambda x: (-x["conversoes"], -x["visitas"]))
gravar("rd_conversoes.json", rows, "RD Station Marketing",
       extra={"periodo": {"start_date": ini, "end_date": fim}})
