"""Correo de novedades del Estatuto Tributario de Tribudata.co.

Arma el resumen segmentado (Estatuto, DUR 1625, Res. 227, doctrina DIAN, Consejo de Estado y CTCP) de una o varias
entradas de data/cambios.json y lo devuelve como asunto, texto plano y HTML compatible con clientes de correo
(tablas y estilos en línea). Con --muestra genera el ejemplo en un archivo HTML sin enviar nada.
"""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

E = html.escape
SITIO = "https://estatuto.tribudata.co/"
BASE_DOCS = "https://normograma.dian.gov.co/dian/compilacion/docs/"
REMITENTE = ("Tribudata.co", "tribudata@tribudata.co")

# colores de cada fuente (los mismos del sitio, modo claro)
COLOR = {"et": "#0B1F3A", "dur": "#1D6FA3", "r227": "#6B3FA0", "doc": "#9A5B13", "jur": "#8E2C3C", "ctcp": "#2E7D32"}
NOMBRE = {"et": "Estatuto Tributario", "dur": "Decreto Único Reglamentario 1625 de 2016", "r227": "Resolución DIAN 227 de 2025",
          "doc": "Doctrina DIAN", "jur": "Consejo de Estado · Sección Cuarta", "ctcp": "Consejo Técnico de la Contaduría Pública"}
CORTO = {"et": "ET", "dur": "DUR 1625", "r227": "Res. 227", "doc": "DIAN", "jur": "CE", "ctcp": "CTCP"}
MAX_ITEMS = 5          # por segmento; el resto se ve en la bitácora del sitio
GENERICOS = re.compile(r"^(MEDIO DE CONTROL|RECURSO DE|SENTENCIA DE|REITERACI|CONDENA EN COSTAS|IMPROCEDENCIA DE LA CONDENA|ASUNTO DE INTER)", re.I)


def oracion(t: str) -> str:
    t = re.sub(r"\s+", " ", (t or "").strip()).rstrip(".")
    return (t[:1].upper() + t[1:].lower()) if t.isupper() else t


def corto(t: str, n: int) -> str:
    t = re.sub(r"\s+", " ", t or "").strip()
    return t if len(t) <= n else t[: t.rfind(" ", 0, n)].rstrip(",;:") + "…"


def tema_doctrina(t: str) -> str:
    return corto(re.sub(r"^(\([^)]*\)\s*)+", "", t or ""), 150)


def tema_sentencia(s: dict) -> str:
    ds = [d.strip() for d in (s.get("descriptores") or "").split("/") if d.strip()]
    utiles = [oracion(d) for d in ds if not GENERICOS.match(d)][:2]
    return " · ".join(utiles) or oracion(s.get("clase") or "Sentencia")


def resumen_doctrina(x: dict, n: int = 260) -> str:
    """Tesis del concepto o, si no la hay, el inicio de su análisis, sin la numeración del documento."""
    t = (x.get("tesis") or "").strip() or (x.get("extracto") or "").strip()
    t = re.sub(r"^\s*(\d+(\.\d+)*[.)]|[IVX]+\.)\s*", "", t)
    return corto(t, n)


def problema_sentencia(s: dict, n: int = 240) -> str:
    """'¿Pregunta del problema jurídico? Sí/No.' a partir del primer problema registrado en la relatoría."""
    for p in s.get("problemas") or []:
        if isinstance(p, (list, tuple)) and p and p[0]:
            r = (p[1] if len(p) > 1 else "") or ""
            r = {"si": "Sí", "sí": "Sí", "no": "No"}.get(r.strip().lower(), r.strip())
            return corto(p[0].strip(), n) + (f" {r}." if r else "")
    return ""


def contra(s: dict) -> str:
    d = (s.get("demandado") or "").strip()
    if "IMPUESTOS Y ADUANAS" in d.upper():
        return "contra la DIAN"
    return ("contra " + d.title().replace(" De ", " de ").replace(" Del ", " del ")) if d else ""


def resumen_frase(n_arts: dict, n_doc: int = 0, n_jur: int = 0, n_ctcp: int = 0) -> str:
    """'4 artículos del ET, 16 conceptos DIAN y 32 sentencias' (la usan el correo y la bitácora del sitio)."""
    partes = []
    for k in ("et", "dur", "r227"):
        n = n_arts.get(k, 0)
        if n:
            partes.append(f"{n} {'artículo' if n == 1 else 'artículos'} {'del ' if k != 'r227' else 'de la '}{CORTO[k]}")
    for n, uno, varios in ((n_doc, "concepto DIAN", "conceptos DIAN"), (n_jur, "sentencia", "sentencias"),
                           (n_ctcp, "concepto CTCP", "conceptos CTCP")):
        if n:
            partes.append(f"{n} {uno if n == 1 else varios}")
    if not partes:
        return "sin cambios"
    return ", ".join(partes[:-1]) + (" y " if len(partes) > 1 else "") + partes[-1]


# ------------------------------------------------------------------ plantilla
def _seg(clave: str, titulo: str, items_html: str, pie: str = "", sub: bool = True) -> str:
    c = COLOR[clave]
    return f"""
<tr><td style="padding:22px 32px 0">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse">
    <tr><td style="border-left:4px solid {c};padding:2px 0 2px 14px">
      <span style="display:inline-block;font:700 11px/1 Arial,Helvetica,sans-serif;letter-spacing:.4px;color:#fff;background:{c};border-radius:4px;padding:4px 7px">{E(CORTO[clave])}</span>
      <div style="font:700 18px/1.3 Georgia,'Times New Roman',serif;color:#14202E;margin:8px 0 2px">{titulo}</div>
      {f'<div style="font:400 13px/1.4 Arial,Helvetica,sans-serif;color:#5B6474">{E(NOMBRE[clave])}</div>' if sub else ''}
    </td></tr>
    <tr><td style="padding:10px 0 0 18px">{items_html}</td></tr>
    {f'<tr><td style="padding:6px 0 0 18px;font:400 13px/1.5 Arial,Helvetica,sans-serif">{pie}</td></tr>' if pie else ''}
  </table>
</td></tr>"""


def _item(titulo: str, detalle: str, url: str = "") -> str:
    t = (f'<a href="{E(url)}" style="color:#1D5FA8;text-decoration:none;font-weight:700">{titulo}</a>' if url
         else f'<span style="color:#14202E;font-weight:700">{titulo}</span>')
    return (f'<p style="margin:0 0 10px;font:400 14px/1.5 Arial,Helvetica,sans-serif;color:#2B3542">{t}'
            f'{"<br>" + detalle if detalle else ""}</p>')


def epi_txt(t: str) -> str:
    t = (t or "").strip().rstrip(".")
    return (t[:1].upper() + t[1:].lower()) if t.isupper() else t


def estructura(d: dict, max_art: int = 8, max_item: int = 4) -> dict:
    """Contenido común del canal de Telegram y del correo: mismos segmentos, mismos elementos, mismos textos y los
    mismos enlaces a la bitácora del sitio, abierta en el punto exacto (artículo, concepto o sentencia)."""
    nov = SITIO + "novedades.html"
    anclas, base = d.get("anclas") or {}, d.get("ancla") or ""
    ancla = lambda i, url="": f"{nov}#n-{anclas.get(i, base)}-{i}" if base else (url or nov)
    seg = lambda clave, ej=None: f"{nov}#n-{anclas.get(ej, base)}-{clave}" if base else nov
    arts = d.get("articulos") or {}
    n_arts = {k: len(v) for k, v in arts.items() if v}
    frase = resumen_frase(n_arts, d.get("n_doctrina", 0), d.get("n_sentencias", 0), d.get("n_ctcp", 0))
    segs = []
    for k in ("et", "dur", "r227"):
        lst = arts.get(k) or []
        if not lst:
            continue
        items = []
        for i, etq, epi, url, tipo in lst[:max_art]:
            cs = (d.get("citas") or {}).get(i, [])
            items.append({"t": etq, "u": ancla(i, url), "nuevo": tipo == "nuevo", "d": corto(epi_txt(epi), 90) if epi_txt(epi) else "",
                          "sep": " · ", "citas": [(c, ancla(i, url)) for c in cs[:3]], "citas_mas": max(0, len(cs) - 3)})
        segs.append({"k": k, "emoji": "📑", "titulo": NOMBRE[k], "n": len(lst), "u": seg(k, lst[0][0]), "items": items,
                     "mas": (f"Ver los {len(lst)} artículos", seg(k, lst[0][0])) if len(lst) > max_art else None})
    if d.get("n_doctrina"):
        lst = d.get("doctrina") or []
        u = seg("doc", (lst or [{}])[0].get("id"))
        segs.append({"k": "doc", "emoji": "🏛", "titulo": "Doctrina DIAN", "n": d["n_doctrina"], "u": u,
                     "items": [{"t": x["rotulo"], "u": ancla(x["id"], x.get("url", "")), "d": corto(tema_doctrina(x["tema"]), 110), "sep": ": "}
                               for x in lst[:max_item]],
                     "mas": (f"Ver los {d['n_doctrina']} conceptos y oficios", u) if d["n_doctrina"] > max_item else None})
    if d.get("n_sentencias"):
        lst = d.get("sentencias") or []
        u = seg("jur", (lst or [{}])[0].get("id"))
        segs.append({"k": "jur", "emoji": "⚖️", "titulo": "Consejo de Estado", "n": d["n_sentencias"], "u": u,
                     "items": [{"t": f"Sentencia {x.get('interno') or x.get('rad') or ''}", "u": ancla(x["id"], x.get("url", "")),
                                "x": corto(contra(x), 60), "d": corto(tema_sentencia(x), 100), "sep": ": "} for x in lst[:max_item]],
                     "mas": (f"Ver las {d['n_sentencias']} sentencias", u) if d["n_sentencias"] > max_item else None})
    if d.get("n_ctcp"):
        lst = d.get("ctcp") or []
        segs.append({"k": "ctcp", "emoji": "📗", "titulo": "CTCP", "n": d["n_ctcp"], "u": seg("ctcp", (lst or [{}])[0].get("id")),
                     "items": [{"t": x["rotulo"], "u": ancla(x["id"], x.get("url", "")), "d": corto(x.get("tema", ""), 100), "sep": ": "}
                               for x in lst[:max_item]], "mas": None})
    return {"fecha": d.get("fecha", ""), "corte": d.get("corte", ""), "frase": frase[:1].upper() + frase[1:], "segs": segs,
            "pie": f"{nov}#n-{base}" if base else nov}


def _linea_item(it: dict, enlace) -> str:
    """'• Título (nuevo) extra · detalle' con el enlace que arme cada canal."""
    return (enlace(it["t"], it["u"]) + (" (nuevo)" if it.get("nuevo") else "") + (f" {_esc(it['x'])}" if it.get("x") else "")
            + ((it["sep"] + _esc(it["d"])) if it.get("d") or it["sep"] == ": " else ""))


def _esc(t) -> str:
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def telegram(e: dict) -> str:
    """Mensaje del canal (HTML de Telegram)."""
    a = lambda t, u: f'<a href="{u}">{_esc(t)}</a>'
    L = ["📘 <b>Estatuto Tributario · Novedades</b>", _esc(e['fecha']) + (f" · corte del normograma DIAN: {_esc(e['corte'])}" if e.get('corte') else ""), "",
         f"<b>{_esc(e['frase'])}</b>"]
    for s in e["segs"]:
        L += ["", f'{s["emoji"]} <b>{a(s["titulo"], s["u"])}</b> ({s["n"]})']
        for it in s["items"]:
            L.append("• " + _linea_item(it, a))
            if it.get("citas"):
                L.append("   ↳ " + ", ".join(a(c, u) for c, u in it["citas"]) + (f" y {it['citas_mas']} más" if it.get("citas_mas") else ""))
        if s.get("mas"):
            L.append("• " + a(*s["mas"]))
    return "\n".join(L) + f'\n\n🔎 <a href="{e["pie"]}">Ver todas las novedades en la bitácora</a>'


def armar(d: dict, nombre: str = "", baja_url: str = "#", limites: tuple = (8, 4)) -> tuple[str, str, str]:
    """d: resultado de enviar_novedades.datos_correo → (asunto, texto, html). El contenido es el mismo del mensaje de
    Telegram (función estructura): mismos segmentos, elementos, textos y enlaces a la bitácora; cambia solo la presentación."""
    e = estructura(d, *limites)
    asunto = f"Novedades del Estatuto Tributario: {e['frase'][:1].lower() + e['frase'][1:]}"
    enl = lambda t, u: f'<a href="{E(u)}" style="color:#1D5FA8;text-decoration:none;font-weight:700">{_esc(t)}</a>'
    segs = []
    for s in e["segs"]:
        items = ""
        for it in s["items"]:
            linea = _linea_item(it, enl)
            if it.get("citas"):
                linea += ('<br><span style="font:400 13px/1.5 Arial,Helvetica,sans-serif;color:#5B6474">↳ '
                          + ", ".join(f'<a href="{E(u)}" style="color:#1D5FA8;text-decoration:none">{_esc(c)}</a>' for c, u in it["citas"])
                          + (f" y {it['citas_mas']} más" if it.get("citas_mas") else "") + "</span>")
            items += f'<p style="margin:0 0 10px;font:400 14px/1.5 Arial,Helvetica,sans-serif;color:#2B3542">• {linea}</p>'
        pie = f'• <a href="{E(s["mas"][1])}" style="color:#1D5FA8">{_esc(s["mas"][0])}</a>' if s.get("mas") else ""
        titulo = (f'{s["emoji"]} <a href="{E(s["u"])}" style="color:#14202E;text-decoration:none">{_esc(s["titulo"])}</a>'
                  f' <span style="font-weight:400;color:#5B6474">({s["n"]})</span>')
        segs.append(_seg(s["k"], titulo, items, pie, sub=NOMBRE[s["k"]] != s["titulo"]))

    saludo = f"Hola, {E(nombre.split()[0])}:" if nombre else "Hola:"
    preheader = f"{e['fecha']}{' · corte del normograma DIAN: ' + e['corte'] if e.get('corte') else ''}. {e['frase']}."
    cuerpo = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light"><title>{E(asunto)}</title></head>
<body style="margin:0;padding:0;background:#E9EDF2">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">{E(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#E9EDF2"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:640px;background:#FFFFFF;border-radius:12px;overflow:hidden">
<tr><td style="background:#0E1A2B;padding:22px 32px">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
    <td style="font:700 22px/1 Georgia,'Times New Roman',serif;color:#FFFFFF">Tribudata.co</td>
    <td align="right" style="font:400 12px/1.3 Arial,Helvetica,sans-serif;color:#9FB3CC">Bitácora de novedades<br>{E(e['fecha'])}</td>
  </tr></table>
  <div style="font:600 30px/1.15 Georgia,'Times New Roman',serif;color:#3E9BF3;margin-top:18px">📘 Estatuto Tributario · Novedades</div>
  <div style="width:56px;height:2px;background:#34CBF4;margin:12px 0 0"></div>
</td></tr>
<tr><td style="padding:26px 32px 4px;font:400 15px/1.6 Arial,Helvetica,sans-serif;color:#2B3542">
  <p style="margin:0 0 10px">{saludo}</p>
  <p style="margin:0 0 6px;color:#5B6474">{E(e['fecha'])}{' · corte del normograma DIAN: ' + E(e['corte']) if e.get('corte') else ''}</p>
  <p style="margin:0 0 4px;font-weight:700;color:#14202E">{E(e['frase'])}</p>
</td></tr>
{''.join(segs)}
<tr><td align="center" style="padding:26px 32px 30px">
  <a href="{E(e['pie'])}" style="display:inline-block;background:#1D6FA3;color:#FFFFFF;font:700 15px/1 Arial,Helvetica,sans-serif;text-decoration:none;padding:14px 26px;border-radius:8px">🔎 Ver todas las novedades en la bitácora</a>
</td></tr>
<tr><td style="background:#F6F8FB;padding:20px 32px;font:400 12px/1.55 Arial,Helvetica,sans-serif;color:#6B7480;border-top:1px solid #E3E8EF">
  Recibes este correo porque al registrarte en el Estatuto Tributario de Tribudata.co autorizaste recibir novedades normativas.
  <a href="{E(baja_url)}" style="color:#1D5FA8">Dejar de recibir estos correos</a> · <a href="{SITIO}privacidad.html" style="color:#1D5FA8">Tratamiento de datos personales</a><br>
  Tribudata.co · Bogotá D.C., Colombia · tribudata@tribudata.co · WhatsApp +57 322 861 4352<br>
  Herramienta de consulta: no sustituye las ediciones oficiales del Diario Oficial ni constituye asesoría tributaria.
</td></tr>
</table></td></tr></table></body></html>"""

    # versión de texto: el mismo mensaje del canal, con las direcciones a la vista
    plano = lambda t, u: f"{t} ({u})"
    texto = [saludo, "", "📘 Estatuto Tributario · Novedades", e['fecha'] + (f" · corte del normograma DIAN: {e['corte']}" if e.get('corte') else ""), "", e["frase"]]
    for s in e["segs"]:
        texto += ["", f"{s['emoji']} {s['titulo']} ({s['n']}): {s['u']}"]
        for it in s["items"]:
            texto.append("• " + html.unescape(_linea_item(it, plano)))
            if it.get("citas"):
                texto.append("   ↳ " + ", ".join(c for c, _u in it["citas"]) + (f" y {it['citas_mas']} más" if it.get("citas_mas") else ""))
        if s.get("mas"):
            texto.append("• " + plano(*s["mas"]))
    texto += ["", f"🔎 Ver todas las novedades en la bitácora: {e['pie']}", "", f"Dejar de recibir estos correos: {baja_url}"]
    return asunto, "\n".join(texto), cuerpo


MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def fecha_larga(iso: str) -> str:
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", iso or "")
    return f"{int(m[3])} de {MESES[int(m[2]) - 1]} de {m[1]}" if m else iso


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--muestra", help="JSON con los datos del ejemplo")
    ap.add_argument("--salida", default="correo_muestra.html")
    ap.add_argument("--nombre", default="")
    a = ap.parse_args()
    datos = json.loads(Path(a.muestra).read_text(encoding="utf-8"))
    asunto, texto, cuerpo = armar(datos, a.nombre, SITIO + "baja.html?t=EJEMPLO")
    Path(a.salida).write_text(cuerpo, encoding="utf-8")
    print("De:", f"{REMITENTE[0]} <{REMITENTE[1]}>")
    print("Asunto:", asunto)
    print(texto)
