"""Le avisa solo al dueño cuando el texto oficial (normograma DIAN) cambió en artículos de la versión propia.

Compara el texto oficial vigente con la copia con la que se sincronizó contenido/ (mismo cálculo del reporte privado
privado/diferencias.html) y avisa únicamente las diferencias que no se habían avisado antes. Nada de esto se publica
ni se anuncia a los usuarios: el cambio llega a la versión propia solo cuando usted lo aplica con aplicar_cambio.py o
desde Actions → «Aplicar cambios a la versión propia».

Variables de entorno (secretos del repositorio):
  AVISO_DUENO_CORREO        correo del dueño que recibe el aviso (con BREVO_API_KEY)
  AVISO_DUENO_TELEGRAM      chat_id del dueño en Telegram (chat privado con el bot; con TELEGRAM_BOT_TOKEN)
  ET_URL_PRIVADO            dirección de la versión completa privada (para el enlace al reporte)

Uso:
  python scripts/avisar_diferencias.py              avisa las diferencias nuevas y las anota en data/aviso_diferencias.json
  python scripts/avisar_diferencias.py --simular    muestra el aviso sin enviarlo ni anotarlo
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import contenido as C  # noqa: E402
from documentos import DOCUMENTOS  # noqa: E402

ESTADO = RAIZ / "data" / "aviso_diferencias.json"
BOGOTA = timezone(timedelta(hours=-5))
BREVO_URL = os.environ.get("ET_BREVO_URL", "https://api.brevo.com/v3/smtp/email")
ETQ = {"modificado": "cambió el texto oficial", "nuevo": "artículo nuevo en el normograma", "retirado": "ya no está en el normograma"}
CORTO = {"et": "ET", "dur": "DUR 1625", "r227": "Res. 227"}


def pendientes() -> list[dict]:
    docs = {d: json.loads((RAIZ / "data" / DOCUMENTOS[d]["json"]).read_text(encoding="utf-8")) for d in C.DOCS_PROPIOS}
    pref = {d: DOCUMENTOS[d]["prefijo"] for d in C.DOCS_PROPIOS}
    return C.diferencias(docs, pref)


def nuevos(difs: list[dict], estado: dict) -> list[dict]:
    """Diferencias que no se habían avisado, o cuyo texto oficial volvió a cambiar desde el último aviso."""
    avisados = estado.get("avisados", {})
    return [x for x in difs if avisados.get(x["id"]) != C.huella(x["oficial"]) + x["estado"]]


def armar(lst: list[dict], url_reporte: str) -> tuple[str, str, str]:
    n = len(lst)
    asunto = f"Versión propia: {n} artículo{'s' if n != 1 else ''} con cambios en el texto oficial"
    filas = [f"{CORTO.get(x['doc'], x['doc'])} {x['numero']} — {ETQ[x['estado']]}" for x in lst]
    texto = (f"{asunto}.\n\n" + "\n".join("• " + f for f in filas[:60]) + (f"\n… y {n - 60} más" if n > 60 else "")
             + f"\n\nReporte con el detalle: {url_reporte}\nPara llevarlos a su versión: Actions → «Aplicar cambios a la versión propia»"
             " o python scripts/aplicar_cambio.py <artículos>.\nEste aviso es solo para usted: los usuarios no ven nada hasta que aplique el cambio.")
    lis = "".join(f"<li>{html.escape(f)}</li>" for f in filas[:60])
    html_ = (f'<div style="font-family:Arial,sans-serif;color:#0B1E3F;max-width:620px"><h2 style="font-size:18px">{html.escape(asunto)}</h2>'
             f'<ul style="line-height:1.6">{lis}</ul>' + (f"<p>… y {n - 60} más.</p>" if n > 60 else "")
             + f'<p><a href="{html.escape(url_reporte)}">Abrir el reporte de diferencias</a></p>'
             '<p style="color:#5A6678;font-size:13px">Para llevarlos a su versión: GitHub → Actions → «Aplicar cambios a la versión propia», '
             "o <code>python scripts/aplicar_cambio.py</code>. Este aviso es solo para usted: los usuarios no ven nada hasta que aplique el cambio.</p></div>")
    return asunto, texto, html_


def correo(asunto: str, texto: str, html_: str) -> bool:
    clave, para = os.environ.get("BREVO_API_KEY", ""), os.environ.get("AVISO_DUENO_CORREO", "")
    if not (clave and para):
        return False
    cfg = json.loads((RAIZ / "cuenta.json").read_text(encoding="utf-8")) if (RAIZ / "cuenta.json").exists() else {}
    rem = {"name": cfg.get("correo_nombre") or "Tribudata.co", "email": cfg.get("correo_remitente") or "tribudata@tribudata.co"}
    try:
        r = requests.post(BREVO_URL, headers={"api-key": clave, "accept": "application/json"}, timeout=60,
                          json={"sender": rem, "to": [{"email": para}], "subject": asunto, "htmlContent": html_, "textContent": texto,
                                "tags": ["aviso-dueno"]})
    except requests.RequestException as e:
        print("Aviso por correo: falló", type(e).__name__)
        return False
    print("Aviso por correo:", "enviado" if r.status_code in (200, 201, 202) else f"falló {r.status_code}")
    return r.status_code in (200, 201, 202)


def telegram(texto: str) -> bool:
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN", ""), os.environ.get("AVISO_DUENO_TELEGRAM", "")
    if not (token and chat):
        return False
    try:
        r = requests.post(f"{os.environ.get('ET_TELEGRAM_URL', 'https://api.telegram.org')}/bot{token}/sendMessage", timeout=60,
                          json={"chat_id": chat, "text": texto[:4000], "disable_web_page_preview": True})
    except requests.RequestException as e:
        print("Aviso por Telegram: falló", type(e).__name__)
        return False
    print("Aviso por Telegram:", "enviado" if r.ok else f"falló {r.status_code}")
    return r.ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--simular", action="store_true")
    a = ap.parse_args()
    estado = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    difs = pendientes()
    lst = nuevos(difs, estado)
    print(f"Diferencias pendientes: {len(difs)} · sin avisar: {len(lst)}")
    if not lst:
        return
    base = (os.environ.get("ET_URL_PRIVADO") or "").rstrip("/")
    asunto, texto, html_ = armar(lst, (base + "/privado/diferencias.html") if base else "privado/diferencias.html (versión completa privada)")
    if a.simular:
        print(texto)
        return
    ok = correo(asunto, texto, html_)
    ok = telegram(texto) or ok
    if not ok:
        print("No se avisó: faltan AVISO_DUENO_CORREO (con BREVO_API_KEY) o AVISO_DUENO_TELEGRAM (con TELEGRAM_BOT_TOKEN).")
        return
    # se anotan todas las diferencias vigentes; las que ya se aplicaron salen solas del estado
    estado = {"avisados": {x["id"]: C.huella(x["oficial"]) + x["estado"] for x in difs},
              "ultimo_aviso": datetime.now(BOGOTA).strftime("%Y-%m-%d %H:%M")}
    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
