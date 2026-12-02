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
def _seg(clave: str, titulo: str, items_html: str, pie: str = "") -> str:
    c = COLOR[clave]
    return f"""
<tr><td style="padding:22px 32px 0">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse">
    <tr><td style="border-left:4px solid {c};padding:2px 0 2px 14px">
      <span style="display:inline-block;font:700 11px/1 Arial,Helvetica,sans-serif;letter-spacing:.4px;color:#fff;background:{c};border-radius:4px;padding:4px 7px">{E(CORTO[clave])}</span>
      <div style="font:700 18px/1.3 Georgia,'Times New Roman',serif;color:#14202E;margin:8px 0 2px">{titulo}</div>
      <div style="font:400 13px/1.4 Arial,Helvetica,sans-serif;color:#5B6474">{E(NOMBRE[clave])}</div>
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


def armar(d: dict, nombre: str = "", baja_url: str = "#") -> tuple[str, str, str]:
    """d: {'corte', 'fecha', 'articulos': {doc: [(id, etiqueta, epígrafe, url, tipo)]}, 'doctrina': [...], 'sentencias': [...],
    'n_doctrina', 'n_sentencias', 'n_ctcp', 'ctcp': [...]} → (asunto, texto, html)"""
    arts = d.get("articulos", {})
    n_arts = {k: len(v) for k, v in arts.items() if v}
    resumen = resumen_frase(n_arts, d.get("n_doctrina", 0), d.get("n_sentencias", 0), d.get("n_ctcp", 0))
    asunto = f"Novedades del Estatuto Tributario: {resumen}"

    # cifras de cabecera
    cifras = []
    for k, n, etq in (("et", sum(n_arts.get(x, 0) for x in ("et", "dur", "r227")), "artículos modificados o nuevos"),
                      ("doc", d.get("n_doctrina", 0), "conceptos y oficios DIAN"),
                      ("jur", d.get("n_sentencias", 0), "sentencias del Consejo de Estado"),
                      ("ctcp", d.get("n_ctcp", 0), "conceptos del CTCP")):
        if n:
            cifras.append(f'<td align="center" style="padding:12px 6px;border-top:3px solid {COLOR[k]};background:#F6F8FB">'
                          f'<div style="font:700 26px/1 Georgia,serif;color:#14202E">{n}</div>'
                          f'<div style="font:400 12px/1.35 Arial,Helvetica,sans-serif;color:#5B6474;margin-top:6px">{etq}</div></td>')
    sep = '<td width="8" style="font-size:0">&nbsp;</td>'
    tabla_cifras = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>{sep.join(cifras)}</tr></table>'
                    if cifras else "")

    segs, sin = [], []
    for k in ("et", "dur", "r227"):
        lst = arts.get(k) or []
        if not lst:
            sin.append(CORTO[k])
            continue
        items = "".join(_item(f"{E(etq)}" + (' <span style="font-weight:400;color:#2E7D32">· nuevo</span>' if tipo == "nuevo" else ""),
                              E(oracion(epi)), url) for _i, etq, epi, url, tipo in lst[:MAX_ITEMS])
        mas = len(lst) - MAX_ITEMS
        pie = f'<a href="{SITIO}novedades.html" style="color:#1D5FA8">Ver los {len(lst)} artículos</a>' if mas > 0 else ""
        segs.append(_seg(k, f"{len(lst)} {'artículo modificado' if len(lst) == 1 else 'artículos con cambios'}", items, pie))
    if d.get("n_doctrina"):
        items = "".join(_item(E(x["rotulo"]), f'<span style="color:#5B6474">{E(x["fecha"])}</span> · {E(tema_doctrina(x["tema"]))}',
                              x.get("url") or (BASE_DOCS + x["archivo"])) for x in d.get("doctrina", [])[:MAX_ITEMS])
        segs.append(_seg("doc", f"{d['n_doctrina']} conceptos y oficios nuevos", items,
                         f'<a href="{SITIO}novedades.html" style="color:#1D5FA8">Ver todos en la bitácora</a>' if d["n_doctrina"] > MAX_ITEMS else ""))
    else:
        sin.append("Doctrina DIAN")
    if d.get("n_sentencias"):
        items = "".join(_item(f"Sentencia {E(x.get('interno') or x.get('rad', ''))}",
                              f'<span style="color:#5B6474">{E(fecha_larga(x.get("fecha", "")))} · {E(contra(x))}</span><br>{E(tema_sentencia(x))}',
                              x.get("url", "")) for x in d.get("sentencias", [])[:MAX_ITEMS])
        segs.append(_seg("jur", f"{d['n_sentencias']} sentencias nuevas", items,
                         f'<a href="{SITIO}novedades.html" style="color:#1D5FA8">Ver las {d["n_sentencias"]} sentencias</a>' if d["n_sentencias"] > MAX_ITEMS else ""))
    else:
        sin.append("Consejo de Estado")
    if d.get("n_ctcp"):
        items = "".join(_item(E(x["rotulo"]), E(corto(x.get("tema", ""), 150)), x.get("url", "")) for x in d.get("ctcp", [])[:MAX_ITEMS])
        segs.append(_seg("ctcp", f"{d['n_ctcp']} conceptos nuevos", items))
    else:
        sin.append("CTCP")

    saludo = f"Hola, {E(nombre.split()[0])}:" if nombre else "Hola:"
    preheader = f"Corte del normograma DIAN: {d.get('corte', '')}. {resumen[:1].upper() + resumen[1:]}."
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
    <td align="right" style="font:400 12px/1.3 Arial,Helvetica,sans-serif;color:#9FB3CC">Bitácora de novedades<br>{E(d.get('fecha', ''))}</td>
  </tr></table>
  <div style="font:600 30px/1.15 Georgia,'Times New Roman',serif;color:#3E9BF3;margin-top:18px">Estatuto Tributario</div>
  <div style="width:56px;height:2px;background:#34CBF4;margin:12px 0 0"></div>
</td></tr>
<tr><td style="padding:26px 32px 4px;font:400 15px/1.6 Arial,Helvetica,sans-serif;color:#2B3542">
  <p style="margin:0 0 10px">{saludo}</p>
  <p style="margin:0 0 18px">El normograma de la DIAN publicó una nueva versión, con corte al <b>{E(d.get('corte', ''))}</b>.
  Este es el resumen de lo que cambió en el Estatuto Tributario de Tribudata.co:</p>
  {tabla_cifras}
</td></tr>
{''.join(segs)}
{f'<tr><td style="padding:18px 32px 0;font:400 13px/1.5 Arial,Helvetica,sans-serif;color:#5B6474">Sin cambios en esta actualización: {E(", ".join(sin))}.</td></tr>' if sin else ''}
<tr><td align="center" style="padding:26px 32px 30px">
  <a href="{SITIO}novedades.html" style="display:inline-block;background:#1D6FA3;color:#FFFFFF;font:700 15px/1 Arial,Helvetica,sans-serif;text-decoration:none;padding:14px 26px;border-radius:8px">Ver la bitácora completa</a>
</td></tr>
<tr><td style="background:#F6F8FB;padding:20px 32px;font:400 12px/1.55 Arial,Helvetica,sans-serif;color:#6B7480;border-top:1px solid #E3E8EF">
  Recibes este correo porque al registrarte en el Estatuto Tributario de Tribudata.co autorizaste recibir novedades normativas.
  <a href="{E(baja_url)}" style="color:#1D5FA8">Dejar de recibir estos correos</a> · <a href="{SITIO}privacidad.html" style="color:#1D5FA8">Tratamiento de datos personales</a><br>
  Tribudata.co · Bogotá D.C., Colombia · tribudata@tribudata.co · WhatsApp +57 322 861 4352<br>
  Herramienta de consulta: no sustituye las ediciones oficiales del Diario Oficial ni constituye asesoría tributaria.
</td></tr>
</table></td></tr></table></body></html>"""

    texto = [saludo.replace("&nbsp;", " "), "",
             f"El normograma de la DIAN publicó una nueva versión, con corte al {d.get('corte', '')}.",
             f"Resumen: {resumen}.", ""]
    for k in ("et", "dur", "r227"):
        for _i, etq, epi, url, _t in (arts.get(k) or [])[:MAX_ITEMS]:
            texto.append(f"- {CORTO[k]} {etq}: {oracion(epi)} {url}")
    for x in d.get("doctrina", [])[:MAX_ITEMS]:
        texto.append(f"- {x['rotulo']} ({x['fecha']}): {tema_doctrina(x['tema'])}")
    for x in d.get("sentencias", [])[:MAX_ITEMS]:
        texto.append(f"- Sentencia {x.get('interno')} ({x.get('fecha')}) {contra(x)}: {tema_sentencia(x)}")
    texto += ["", f"Bitácora completa: {SITIO}novedades.html", "", f"Dejar de recibir estos correos: {baja_url}"]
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
