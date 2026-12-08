"""Funções compartilhadas pelos coletores. Nada aqui imprime dados de negócio:
os logs do GitHub Actions de um repositório público são públicos."""
import json, os, datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Sao_Paulo")
DATA_DIR = os.environ.get("DATA_DIR", "data")


def agora_brasilia():
    return datetime.datetime.now(TZ)


def carimbo():
    return agora_brasilia().strftime("%d/%m/%Y %H:%M")


def r2(v):
    return round(float(v or 0), 2)


def gravar(nome, rows, conta, extra=None):
    os.makedirs(DATA_DIR, exist_ok=True)
    doc = {"rows": rows, "meta": [{"label": "Conta", "value": conta},
                                  {"label": "Sincronizado em", "value": carimbo()}]}
    if extra:
        doc.update(extra)
    with open(os.path.join(DATA_DIR, nome), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, allow_nan=False)
    print(f"ok {nome}: {len(rows)} linhas")


def exigir(*nomes):
    faltando = [n for n in nomes if not os.environ.get(n)]
    if faltando:
        raise SystemExit("segredos ausentes: " + ", ".join(faltando))
    return [os.environ[n] for n in nomes]
