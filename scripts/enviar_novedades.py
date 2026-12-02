"""Envía por correo el resumen de novedades del Estatuto Tributario a los usuarios registrados que lo autorizaron.

Se ejecuta en GitHub Actions después de la corrida de las 6:23 p. m. (hora Bogotá). Reglas:
* Máximo un correo al día. Junta todas las entradas de data/cambios.json que aún no se han enviado.
* Solo a quien marcó la casilla opcional de comunicaciones (perfiles.acepta_comunicaciones) y tiene el correo confirmado.
* Cada correo trae su enlace personal para darse de baja (baja.html?t=<token>), además de la cabecera List-Unsubscribe.
* Nunca repite: cada envío queda anotado por usuario en la tabla public.novedades_envios de Supabase. Si el proveedor
  de correo llega a su límite diario, el envío queda "en curso" y se termina en la siguiente corrida.
* El estado (qué entradas ya se enviaron) se guarda en data/correo_novedades.json, sin datos personales.

Variables de entorno (secretos del repositorio, nunca en el código ni en el sitio):
  BREVO_API_KEY         clave de API de Brevo (SMTP & API → API Keys)
  SUPABASE_SECRET_KEY   clave secreta de Supabase (sb_secret_…), solo para leer destinatarios y anotar envíos

Uso:
  python scripts/enviar_novedades.py                    envío normal (respeta la regla de uno al día)
  python scripts/enviar_novedades.py --prueba a@b.co    envía el resumen pendiente solo a ese correo (no cambia el estado)
  python scripts/enviar_novedades.py --simular          arma el correo y lo guarda en correo_simulado.html, sin enviar
  python scripts/enviar_novedades.py --telegram         publica el resumen pendiente en el canal de Telegram
                                                        (TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID; con --forzar publica
                                                        la última actualización aunque ya se haya publicado)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from correo_novedades import SITIO, armar  # noqa: E402
from documentos import DOCUMENTOS, doc_de_id  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"
ESTADO = DATA / "correo_novedades.json"
BOGOTA = timezone(timedelta(hours=-5))
BREVO_URL = os.environ.get("ET_BREVO_URL", "https://api.brevo.com/v3/smtp/email")


def leer(p: Path, defecto):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else defecto


def oculto(correo: str) -> str:
    u, _, d = correo.partition("@")
    return (u[:2] + "•••@" + d) if d else "•••"


def fichas(carpeta: str, ids: set[str]) -> dict:
    """Busca las fichas de doctrina, jurisprudencia o CTCP por id en data/<carpeta>/<año>.json."""
    out = {}
    if not ids:
        return out
    for f in sorted((DATA / carpeta).glob("*.json"), reverse=True):
        d = leer(f, {})
        for k, v in (d.items() if isinstance(d, dict) else ((x.get("id"), x) for x in d)):
            if k in ids:
                out[k] = v
        if len(out) == len(ids):
            break
    return out


MESES_CORTOS = "ene. feb. mar. abr. may. jun. jul. ago. sep. oct. nov. dic.".split()


def etiqueta_cita(t: str) -> str:
    """Nombre corto de lo que cita una nota del desplegable: 'Sentencia 30945 (15 oct. 2026)', 'Concepto 18691 de 2026'…"""
    import re
    t = t or ""
    m = re.search(r"Expediente[^()]*\((\d{3,6})\)", t) or re.search(r"\d{5}-\d{2}-\d{2}-\d{3}-\d{4}-\d{5}-\d{2}\s*\((\d{3,6})\)", t)
    if m:
        f = re.search(r"de\s+(\d{1,2})\s+de\s+([a-záéíóú]+)\s+de\s+(\d{4})", t[m.end():m.end() + 60], re.I)
        fecha = f" ({f[1]} {MESES_CORTOS[MESES.index(f[2].lower())]} {f[3]})" if f and f[2].lower() in MESES else ""
        return f"Sentencia {m[1]}{fecha}"
    m = re.search(r"\b(Concepto|Oficio)(?:\s+(?:General|Unificado))?(?:\s+DIAN)?(?:\s+No\.?)?\s+(\d[\d.]*)\s+de\s+(\d{4})", t, re.I)
    if m:
        return f"{m[1].capitalize()} {m[2]} de {m[3]}"
    m = re.match(r"^\s*(\d{4})\s*:\s*(.+)$", t)
    if m:
        nums = re.findall(r"\d[\d.]*", m[2])
        return f"{'Concepto' if len(nums) == 1 else 'Conceptos'} {', '.join(nums[:4])}{' y otros' if len(nums) > 4 else ''} de {m[1]}"
    from correo_novedades import corto
    return corto(t, 70)


def datos_correo(entradas: list[dict]) -> dict:
    """Une varias entradas de la bitácora en un solo resumen segmentado por fuente."""
    arts_doc = {}
    for doc, info in DOCUMENTOS.items():
        j = leer(DATA / info["json"], {"articulos": []})
        arts_doc[doc] = {a["id"]: a for a in j["articulos"]}
    nuevos, modif, elim = [], [], set()
    from diferencias import slug_fecha
    anclas, citas = {}, {}            # id -> actualización donde aparece en la bitácora; artículo -> sentencias/conceptos citados
    for e in sorted(entradas, key=lambda x: x["fecha"]):
        # los artículos cuyo único cambio fue de formato en el normograma no se anuncian
        slug = slug_fecha(e["fecha"])
        det = leer(DATA / "cambios_detalle" / f"{slug}.json", {})
        e = dict(e, modificados=[i for i in e.get("modificados", []) if det.get(i, {"sin_detalle": True})])
        for i in e.get("nuevos", []) + e.get("modificados", []) + e.get("doctrina_ids", []) + e.get("jurisprudencia_ids", []) + e.get("ctcp_ids", []):
            anclas[i] = slug
        for i in e.get("modificados", []):
            d = det.get(i) or {}
            et = (["cambio en el texto"] if d.get("texto") else []) + [etiqueta_cita(x[1]) for x in (d.get("notas") or {}).get("agregadas", [])]
            citas[i] = list(dict.fromkeys(citas.get(i, []) + et))
        for i in e.get("eliminados", []):
            elim.add(i)
        for i in e.get("nuevos", []):
            if i not in nuevos:
                nuevos.append(i)
            elim.discard(i)
        for i in e.get("modificados", []):
            if i not in modif and i not in nuevos:
                modif.append(i)
    articulos = {}
    for tipo, lista in (("nuevo", nuevos), ("mod", modif)):
        for i in lista:
            if i in elim:
                continue
            doc = doc_de_id(i)
            a = arts_doc.get(doc, {}).get(i)
            if not a:
                continue
            etq = a["numero"] if a.get("anexo") else f"Art. {a['numero']}"
            url = f"{SITIO}{DOCUMENTOS[doc]['dir']}/{i[len(DOCUMENTOS[doc]['prefijo']):]}.html"
            articulos.setdefault(doc, []).append((i, etq, a.get("epigrafe") or "", url, tipo))

    def junta(clave_ids, clave_n):
        ids, n = [], 0
        for e in entradas:
            n += int(e.get(clave_n) or 0)
            ids += [x for x in e.get(clave_ids, []) if x not in ids]
        return ids, max(n, len(ids))

    doc_ids, n_doc = junta("doctrina_ids", "doctrina_nuevos")
    jur_ids, n_jur = junta("jurisprudencia_ids", "jurisprudencia_nuevas")
    ctcp_ids, n_ctcp = junta("ctcp_ids", "ctcp_nuevos")
    fd, fj, fc = fichas("doctrina", set(doc_ids)), fichas("jurisprudencia", set(jur_ids)), fichas("ctcp", set(ctcp_ids))
    ver = SITIO + "index.html?ver="
    doctrina = [dict(id=k, rotulo=x.get("rotulo", ""), fecha=x.get("fecha", ""), tema=x.get("tema", ""), archivo=x.get("archivo", ""),
                     url=ver + k) for k, x in fd.items()]
    doctrina.sort(key=lambda x: _fecha_es(x["fecha"]), reverse=True)
    sentencias = [dict(x, id=k, url=ver + k) for k, x in fj.items()]
    sentencias.sort(key=lambda x: x.get("fecha", ""), reverse=True)
    ctcp = [dict(id=k, rotulo=f"Concepto {x.get('num', '')} de {x.get('anio', '')}", tema=x.get("tema", ""), url=ver + k) for k, x in fc.items()]
    ultima = max(entradas, key=lambda x: x["fecha"])
    f = datetime.strptime(ultima["fecha"], "%Y-%m-%d %H:%M")
    return {"fecha": f"{f.day} de {MESES[f.month - 1]} de {f.year}", "corte": ultima.get("corte", ""),
            "anclas": anclas, "citas": citas, "ancla": slug_fecha(ultima["fecha"]),
            "articulos": articulos, "n_doctrina": n_doc, "doctrina": doctrina, "n_sentencias": n_jur, "sentencias": sentencias,
            "n_ctcp": n_ctcp, "ctcp": ctcp}


MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def _fecha_es(s: str):
    import re
    m = re.match(r"(\d+) de (\w+) de (\d+)", s or "")
    return (int(m[3]), MESES.index(m[2]) + 1 if m[2] in MESES else 0, int(m[1])) if m else (0, 0, 0)


def hay_algo(d: dict) -> bool:
    return bool(any(d["articulos"].values()) or d["n_doctrina"] or d["n_sentencias"] or d["n_ctcp"])


# ------------------------------------------------------------------ servicios
class Supabase:
    def __init__(self, url: str, clave: str):
        self.url, self.h = url.rstrip("/"), {"apikey": clave, "Content-Type": "application/json"}

    def destinatarios(self, envio: str) -> list[dict]:
        r = requests.post(f"{self.url}/rest/v1/rpc/destinatarios_novedades", headers=self.h, json={"p_envio": envio}, timeout=60)
        r.raise_for_status()
        return r.json()

    def anotar(self, envio: str, usuario: str):
        r = requests.post(f"{self.url}/rest/v1/novedades_envios", headers=dict(self.h, Prefer="resolution=ignore-duplicates"),
                          json={"envio": envio, "usuario": usuario}, timeout=60)
        r.raise_for_status()


def enviar(clave: str, remitente: tuple[str, str], correo: str, nombre: str, asunto: str, texto: str, html_: str, baja: str):
    cuerpo = {"sender": {"name": remitente[0], "email": remitente[1]}, "to": [{"email": correo, **({"name": nombre} if nombre else {})}],
              "replyTo": {"email": remitente[1], "name": remitente[0]}, "subject": asunto, "htmlContent": html_, "textContent": texto,
              "headers": {"List-Unsubscribe": f"<{baja}>, <mailto:{remitente[1]}?subject=Baja%20novedades>"}, "tags": ["novedades"]}
    for intento in range(3):
        r = requests.post(BREVO_URL, headers={"api-key": clave, "accept": "application/json"}, json=cuerpo, timeout=60)
        if r.status_code in (200, 201, 202):
            return True, ""
        if r.status_code in (429, 500, 502, 503) and intento < 2:
            time.sleep(5 * (intento + 1))
            continue
        return False, f"{r.status_code} {r.text[:200]}"
    return False, "sin respuesta"


# ------------------------------------------------------------------ Telegram
def _h(t) -> str:
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def mensaje_telegram(d: dict, MAX_ART: int = 8, MAX_ITEM: int = 4) -> str:
    """Resumen para el canal (HTML de Telegram, máx. 4096 caracteres). Todos los enlaces llevan a la bitácora del sitio,
    abierta en el punto exacto (artículo, concepto o sentencia), para que desde ahí se consulte la ficha completa."""
    from correo_novedades import CORTO, NOMBRE, contra, corto, resumen_frase, tema_doctrina, tema_sentencia
    nov = SITIO + "novedades.html"
    ancla = lambda i: f"{nov}#n-{d['anclas'].get(i, d['ancla'])}-{i}"
    seg = lambda clave, ej=None: f"{nov}#n-{d['anclas'].get(ej, d['ancla'])}-{clave}"     # segmento en la actualización donde aparece
    n_arts = {k: len(v) for k, v in d["articulos"].items() if v}
    frase = resumen_frase(n_arts, d["n_doctrina"], d["n_sentencias"], d["n_ctcp"])
    L = ["📘 <b>Estatuto Tributario · Novedades</b>", f"{_h(d['fecha'])} · corte del normograma DIAN: {_h(d['corte'])}", "",
         f"<b>{_h(frase[:1].upper() + frase[1:])}</b>"]
    for k in ("et", "dur", "r227"):
        lst = d["articulos"].get(k) or []
        if not lst:
            continue
        L += ["", f'📑 <b><a href="{seg(k, lst[0][0])}">{_h(NOMBRE[k])}</a></b> ({len(lst)})']
        for i, etq, epi, _url, tipo in lst[:MAX_ART]:
            L.append(f'• <a href="{ancla(i)}">{_h(etq)}</a>' + (" (nuevo)" if tipo == "nuevo" else "") + (f" · {_h(corto(epi_txt(epi), 90))}" if epi_txt(epi) else ""))
            cs = d["citas"].get(i, [])
            if cs:
                L.append("   ↳ " + ", ".join(f'<a href="{ancla(i)}">{_h(c)}</a>' for c in cs[:3]) + (f" y {len(cs) - 3} más" if len(cs) > 3 else ""))
        if len(lst) > MAX_ART:
            L.append(f'• <a href="{seg(k, lst[0][0])}">Ver los {len(lst)} artículos</a>')
    if d["n_doctrina"]:
        L += ["", f'🏛 <b><a href="{seg("doc", (d["doctrina"] or [{}])[0].get("id"))}">Doctrina DIAN</a></b> ({d["n_doctrina"]})']
        L += [f'• <a href="{ancla(x["id"])}">{_h(x["rotulo"])}</a>: {_h(corto(tema_doctrina(x["tema"]), 110))}' for x in d["doctrina"][:MAX_ITEM]]
        if d["n_doctrina"] > MAX_ITEM:
            L.append(f'• <a href="{seg("doc", (d["doctrina"] or [{}])[0].get("id"))}">Ver los {d["n_doctrina"]} conceptos y oficios</a>')
    if d["n_sentencias"]:
        L += ["", f'⚖️ <b><a href="{seg("jur", (d["sentencias"] or [{}])[0].get("id"))}">Consejo de Estado</a></b> ({d["n_sentencias"]})']
        L += [f'• <a href="{ancla(x["id"])}">Sentencia {_h(x.get("interno") or x.get("rad") or "")}</a> {_h(corto(contra(x), 60))}: '
              f'{_h(corto(tema_sentencia(x), 100))}' for x in d["sentencias"][:MAX_ITEM]]
        if d["n_sentencias"] > MAX_ITEM:
            L.append(f'• <a href="{seg("jur", (d["sentencias"] or [{}])[0].get("id"))}">Ver las {d["n_sentencias"]} sentencias</a>')
    if d["n_ctcp"]:
        L += ["", f'📗 <b><a href="{seg("ctcp", (d["ctcp"] or [{}])[0].get("id"))}">CTCP</a></b> ({d["n_ctcp"]})']
        L += [f'• <a href="{ancla(x["id"])}">{_h(x["rotulo"])}</a>: {_h(corto(x["tema"], 100))}' for x in d["ctcp"][:MAX_ITEM]]
    pie = f'\n\n🔎 <a href="{nov}#n-{d["ancla"]}">Ver todas las novedades en la bitácora</a>'
    return "\n".join(L) + pie


def visible(html_: str) -> int:
    """Largo del texto que cuenta Telegram (sin etiquetas HTML)."""
    import html as h
    import re
    return len(h.unescape(re.sub(r"<[^>]+>", "", html_)))


def mensaje_telegram_ajustado(d: dict) -> str:
    """Reduce los elementos por segmento hasta que el mensaje quepa en el límite de Telegram (4096 caracteres)."""
    for ma, mi in ((8, 4), (6, 3), (4, 3), (3, 2), (2, 2), (1, 1), (0, 0)):
        t = mensaje_telegram(d, ma, mi)
        if visible(t) <= 4000:
            return t
    return t


def epi_txt(t: str) -> str:
    t = (t or "").strip().rstrip(".")
    return (t[:1].upper() + t[1:].lower()) if t.isupper() else t


def publicar_telegram(a, cambios: list, estado: dict, hoy: str):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN", ""), os.environ.get("TELEGRAM_CHAT_ID", "")
    if not (token and chat):
        print("Telegram: faltan los secretos TELEGRAM_BOT_TOKEN o TELEGRAM_CHAT_ID; no se publica nada.")
        return
    if "telegram_hasta" not in estado and not a.forzar:
        estado["telegram_hasta"] = cambios[0]["fecha"] if cambios else ""
        ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("Telegram: estado inicial creado; se publicará a partir de la próxima actualización.")
        return
    desde = estado.get("telegram_hasta", "")
    entradas = [c for c in cambios if c["fecha"] > desde]
    if a.forzar:
        entradas = entradas or cambios[:1]
    elif estado.get("telegram_ultimo") == hoy:
        print("Telegram: ya se publicó hoy; lo pendiente sale mañana.")
        return
    if not entradas:
        print("Telegram: no hay novedades pendientes.")
        return
    datos = datos_correo(entradas)
    if hay_algo(datos):
        texto = mensaje_telegram_ajustado(datos)
        r = requests.post(f"{os.environ.get('ET_TELEGRAM_URL', 'https://api.telegram.org')}/bot{token}/sendMessage",
                          json={"chat_id": chat, "text": texto, "parse_mode": "HTML", "link_preview_options": {"is_disabled": True}},
                          timeout=60)
        if not r.ok:
            print(f"Telegram: no se pudo publicar ({r.status_code}): {r.text[:300]}")
            sys.exit(1)
        print("Telegram: resumen publicado en el canal.")
        estado["telegram_ultimo"] = hoy
    else:
        print("Telegram: las entradas pendientes no traen nada que avisar.")
    estado["telegram_hasta"] = max(estado.get("telegram_hasta", ""), max(c["fecha"] for c in entradas))
    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ principal
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prueba", help="enviar solo a este correo, sin tocar el estado")
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--forzar", action="store_true", help="ignorar la regla de un correo al día")
    ap.add_argument("--telegram", action="store_true", help="publicar en el canal de Telegram en vez de enviar correos")
    a = ap.parse_args()

    cfg = leer(DATA / "cuenta.json", {})
    remitente = (cfg.get("correo_nombre") or "Tribudata.co", cfg.get("correo_remitente") or "tribudata@tribudata.co")
    maximo = int(cfg.get("correo_max_diario") or 250)
    cambios = leer(DATA / "cambios.json", [])
    estado = leer(ESTADO, {})
    hoy = datetime.now(BOGOTA).strftime("%Y-%m-%d")
    if a.telegram:
        publicar_telegram(a, cambios, estado, hoy)
        return

    if not estado.get("incluido_hasta") and not a.prueba and not a.simular:
        # primera vez: no se envía el historial; desde aquí en adelante sí
        estado = {"incluido_hasta": cambios[0]["fecha"] if cambios else "", "ultimo_envio": "", "en_curso": None}
        ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("Correo de novedades: estado inicial creado; se enviará a partir de la próxima actualización.")
        return

    desde = estado.get("incluido_hasta", "")
    en_curso = estado.get("en_curso")
    hasta = en_curso["hasta"] if en_curso else (cambios[0]["fecha"] if cambios else "")
    entradas = [c for c in cambios if desde < c["fecha"] <= hasta]
    if a.prueba or a.simular:
        entradas = entradas or cambios[:1]          # en pruebas, si no hay pendientes, usa la última actualización
    if not entradas:
        print("Correo de novedades: no hay novedades pendientes.")
        return
    if not en_curso and estado.get("ultimo_envio") == hoy and not (a.forzar or a.prueba or a.simular):
        print("Correo de novedades: ya se envió uno hoy; lo pendiente sale mañana.")
        return

    datos = datos_correo(entradas)
    if not hay_algo(datos):
        print("Correo de novedades: las entradas pendientes no traen nada que avisar.")
        if not (a.prueba or a.simular):
            estado.update(incluido_hasta=hasta, en_curso=None)
            ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return

    if a.simular:
        asunto, texto, html_ = armar(datos, "Ronald Fonseca", SITIO + "baja.html?t=SIMULADO")
        Path("correo_simulado.html").write_text(html_, encoding="utf-8")
        print("Asunto:", asunto)
        print(texto)
        return

    brevo = os.environ.get("BREVO_API_KEY", "")
    if not brevo:
        print("Correo de novedades: falta el secreto BREVO_API_KEY; no se envía nada.")
        return

    if a.prueba:
        asunto, texto, html_ = armar(datos, "", SITIO + "baja.html")
        ok, err = enviar(brevo, remitente, a.prueba, "", "[Prueba] " + asunto, texto, html_, SITIO + "baja.html")
        print(f"Prueba a {oculto(a.prueba)}: {'enviada' if ok else 'falló ' + err}")
        if not ok:
            sys.exit(1)
        return

    secreta = os.environ.get("SUPABASE_SECRET_KEY", "")
    if not (secreta and cfg.get("supabase_url")):
        print("Correo de novedades: falta SUPABASE_SECRET_KEY o supabase_url; no se envía nada.")
        return
    sb = Supabase(cfg["supabase_url"], secreta)
    envio = en_curso["id"] if en_curso else f"{hoy} hasta {hasta}"
    lista = sb.destinatarios(envio)
    print(f"Correo de novedades {envio}: {len(lista)} destinatarios pendientes.")
    enviados = fallidos = resueltos = 0
    for p in lista[:maximo]:
        baja = f"{SITIO}baja.html?t={p['token_baja']}"
        asunto, texto, html_ = armar(datos, p.get("nombre") or "", baja)
        ok, err = enviar(brevo, remitente, p["correo"], p.get("nombre") or "", asunto, texto, html_, baja)
        if ok:
            sb.anotar(envio, p["usuario"])
            enviados += 1
            resueltos += 1
        else:
            fallidos += 1
            print(f"  no se pudo enviar a {oculto(p['correo'])}: {err}")
            if err.startswith(("401", "402", "403")):      # clave inválida, sin saldo o remitente no autorizado
                break
            if err.startswith("400"):                       # dirección rechazada: no se reintenta en este envío
                sb.anotar(envio, p["usuario"])
                resueltos += 1
        time.sleep(0.15)
    quedan = len(lista) - resueltos
    print(f"Enviados: {enviados} · fallidos: {fallidos} · quedan: {quedan}")
    if quedan > 0:
        estado.update(en_curso={"id": envio, "hasta": hasta}, ultimo_envio=hoy)
    else:
        estado.update(incluido_hasta=hasta, en_curso=None, ultimo_envio=hoy)
    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
