"""Marco Técnico Contable (MTC): Ley 1314 de 2009, DUR 2420 de 2015 y su catálogo de normas, concordados con
los conceptos y orientaciones técnicas del Consejo Técnico de la Contaduría Pública (CTCP).

Fuentes
  * Ley 1314 de 2009 y Decreto 2420 de 2015: compilación jurídica de Colpensiones (mismo formato de cajas de
    notas que el normograma DIAN), con notas de vigencia, concordancias y legislación anterior.
  * Compilaciones normativas oficiales del CTCP (anexos 1 a 6 del DUR 2420): de ellas solo se extrae el ÍNDICE
    (en qué página está cada norma, sección y párrafo) para enlazar al PDF oficial. El texto de las NIIF, la NIIF
    para las Pymes y las NIA es de la Fundación IFRS y de IFAC y no se republica.
  * Conceptos del CTCP (data/ctcp_meta.json + textos en data/ctcp_txt) y documentos de orientación técnica (DOT).

Uso:
  python scripts/mtc.py normativa            # data/fuente_mtc/*.htm -> data/mtc/{ley1314,dur2420}.json
  python scripts/mtc.py compilaciones DIR     # PDF oficiales del CTCP -> data/mtc/indice_compilaciones.json
  python scripts/mtc.py dots LOTE.json        # PDF de los DOT -> data/mtc/dot_txt/*.txt.gz
  python scripts/mtc.py conceptos             # fichas MTC de los conceptos 2014+ -> data/mtc/conceptos/<año>.json
  python scripts/mtc.py todo                  # normativa + conceptos (lo usa scripts/actualizar.py)
  python scripts/mtc.py descargar             # baja la normativa de Colpensiones si cambió
"""
from __future__ import annotations

import gzip
import hashlib
import html as H
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
DATOS = RAIZ / "data" / "mtc"
FUENTE = RAIZ / "data" / "fuente_mtc"
BASE_COLP = "https://normativa.colpensiones.gov.co/colpensiones/compilacion/docs/"
CTCP = "https://www.ctcp.gov.co"

NORMATIVA = {
    "l1314": {"archivo": "ley_1314_2009", "nombre": "Ley 1314 de 2009", "corto": "Ley 1314",
              "largo": "Ley 1314 de 2009 — principios y normas de contabilidad, información financiera y aseguramiento de la información",
              "pagina": "ley-1314.html"},
    "d2420": {"archivo": "decreto_2420_2015", "nombre": "Decreto 2420 de 2015", "corto": "DUR 2420",
              "largo": "Decreto 2420 de 2015 — Único Reglamentario de las Normas de Contabilidad, de Información Financiera y de Aseguramiento de la Información",
              "pagina": "dur-2420.html"},
}


# ================================================================ utilidades
def plano(fr: str) -> str:
    t = re.sub(r"<br\s*/?>|</p>|</td>|</tr>|</li>", "\n", fr, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = H.unescape(t).replace("\xa0", " ")
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    return re.sub(r"\n\s*", "\n", t).strip()


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9.]+", "-", s).strip("-").lower() or "x"


def sin_tildes(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def leer(p: Path) -> str:
    return p.read_bytes().decode("cp1252", errors="replace")


def guardar(p: Path, obj, compacto=True):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":") if compacto else None,
                            indent=None if compacto else 1), encoding="utf-8")


# ================================================================ normativa (Colpensiones)
def parsear_js(js: str) -> dict:
    pat = re.compile(r'function insRow(\d+)\(\)\s*\{\s*var description = new Array\(\);\s*description\[0\] = "(.*?)";\s*var z=', re.S)
    out = {}
    for num, cont in pat.findall(js):
        cont = cont.replace('\\"', '"').replace("\\'", "'").replace("\\\\", "\\")
        cont = re.sub(r"^\s*<tbody>\s*<tr>\s*<td>", "", cont)
        cont = re.sub(r"</td>\s*</tr>\s*</tbody>\s*$", "", cont)
        out[int(num)] = cont.strip()
    return out


RE_CAJA = re.compile(r'<div>\s*<a class="caja_vja_encabezado[^"]*" href="javascript:insRow(\d+)\(\)">(.*?)</a>\s*</div>\s*'
                     r'<table id="Table\1" class="([^"]*)"[^>]*>\s*</table>', re.S | re.I)
CLASE_CAJA = {"caja_vja_v": "vigencia", "caja_vja_c": "concordancia", "caja_vja_la": "anterior"}
RE_ANCLA = re.compile(r'<a\b[^>]*\bname="([^"]*)"[^>]*>(.*?)</a>', re.S | re.I)
RE_ENC_ANCLA = re.compile(r"^(LIBRO|PARTE|T[IÍ]TULO|CAP[IÍ]TULO|SECCI[OÓ]N|ANEXO|PIES DE P)", re.I)


def anclas_utiles(cuerpo: str) -> list:
    """Anclas que abren una unidad: artículos y encabezados del articulado, cada anexo y los capítulos de los
    anexos con texto propio (3 y 5). Las demás anclas (párrafos dentro de los anexos) quedan dentro de su unidad."""
    out, anexo = [], None
    for m in RE_ANCLA.finditer(cuerpo):
        n = H.unescape(m.group(1)).strip()
        if not n or n.lower() in ("documento_top", "inicio") or n.startswith("NP"):
            continue
        u = sin_tildes(n).upper()
        if u.startswith("ANEXO"):
            anexo = u
            out.append(m)
        elif u.startswith("PIES DE P"):
            out.append(m)
            anexo = "PIES"
        elif anexo is None and (re.fullmatch(r"\d+(?:\.\d+)*", n) or RE_ENC_ANCLA.match(n)):
            out.append(m)
        elif anexo in ("ANEXO 3", "ANEXO 5") and re.match(r"CAPITULO\s+[IVXL]+$", u):
            out.append(m)
    return out
ARCHIVO_DOC = {v["archivo"] + ".htm": k for k, v in NORMATIVA.items()}


def limpiar_html(fr: str, doc: str) -> str:
    """Quita adornos del visor y reescribe enlaces: a la misma compilación -> ancla interna; a otras normas -> Colpensiones."""
    fr = re.sub(r'<div class="ir-arriba">.*?</div>', "", fr, flags=re.S | re.I)
    fr = re.sub(r"<img\b[^>]*>", "", fr, flags=re.I)
    fr = re.sub(r'<a\b[^>]*\bname="[^"]*"[^>]*>(.*?)</a>', r'<strong class="ancla">\1</strong>', fr, flags=re.S | re.I)
    fr = re.sub(r"\s(?:style|class|id|onclick|align|width|cellpadding|cellspacing|border)=(\"[^\"]*\"|'[^']*'|\S+)", "", fr, flags=re.I)

    def href(m):
        url = H.unescape(m.group(2))
        if url.startswith(("http://", "https://", "mailto:")):
            return f'href="{H.escape(url)}" target="_blank" rel="noopener"'
        if url.startswith("javascript:") or not url:
            return 'href="#"'
        arch, _, frag = url.partition("#")
        dest = doc if arch == "" else ARCHIVO_DOC.get(arch)
        if dest and frag and frag.lower() not in ("inicio", "0"):
            return f'href="mtc:{dest}/{H.escape(frag)}"'
        if dest:
            return f'href="mtc:{dest}/"'
        return f'href="{BASE_COLP}{H.escape(url)}" target="_blank" rel="noopener"'

    fr = re.sub(r"""href=(["'])(.*?)\1""", href, fr, flags=re.I)
    fr = re.sub(r"<(/?)(?:font|span)\b[^>]*>", "", fr, flags=re.I)
    fr = re.sub(r"<p>\s*</p>", "", fr)
    return fr.strip()


def bloques(fr: str, cajas: dict, doc: str, solo_notas=False) -> list:
    out, pos = [], 0
    for m in RE_CAJA.finditer(fr):
        previo = fr[pos:m.start()]
        if plano(previo) and not solo_notas:
            out.append({"t": "txt", "h": limpiar_html(previo, doc)})
        et = plano(m.group(2))
        out.append({"t": "caja", "e": et if len(et) < 60 else "Notas del Editor",
                    "c": CLASE_CAJA.get(m.group(3).split()[0], "otra"), "h": limpiar_html(cajas.get(int(m.group(1)), ""), doc)})
        pos = m.end()
    resto = fr[pos:]
    if plano(resto) and not solo_notas:
        out.append({"t": "txt", "h": limpiar_html(resto, doc)})
    return out


# anexos con texto de la Fundación IFRS o de IFAC: solo encabezado, notas de vigencia y enlace a la compilación oficial
ANEXOS_SOLO_INDICE = {"ANEXO 1": "g1", "ANEXO 2": "g2", "ANEXO 2.1": "g2", "ANEXO 4": "ase", "ANEXO 4.1": "ase"}
NIVEL = {"LIBRO": 1, "PARTE": 2, "TITULO": 3, "CAPITULO": 4, "SECCION": 5, "ANEXO": 1}


def normativa_doc(clave: str, fuente: Path = FUENTE) -> dict:
    cfg = NORMATIVA[clave]
    h = leer(fuente / f"{cfg['archivo']}.htm")
    js_p = fuente / f"{cfg['archivo']}.js"
    cajas = parsear_js(leer(js_p)) if js_p.exists() else {}
    ini = h.find("<main")
    fin = h.find("</main>")
    cuerpo = h[ini:fin if fin > 0 else len(h)]
    anclas = anclas_utiles(cuerpo)
    # encabezado del documento (título, epígrafe, notas generales): lo anterior a la primera ancla
    unidades = []
    cab = cuerpo[:anclas[0].start()] if anclas else cuerpo
    cab = cab[cab.find('<p'):] if '<p' in cab else cab
    unidades.append({"id": "encabezado", "tipo": "pre", "titulo": cfg["nombre"], "b": bloques(cab, cajas, clave)})
    anexo, ruta = None, []
    for i, m in enumerate(anclas):
        nombre = H.unescape(m.group(1)).strip()
        rotulo = plano(m.group(2)).replace("\n", " ").strip()
        fr = cuerpo[m.end():anclas[i + 1].start() if i + 1 < len(anclas) else len(cuerpo)]
        llave = sin_tildes(nombre).upper()
        if llave.startswith("PIES DE PAGINA"):
            continue
        am = re.match(r"ANEXO\s+([\d.]+)", llave)
        if am:
            anexo = "ANEXO " + am.group(1)
        art = re.match(r"(?:<ARTICULO>\s*)?(?:ARTICULO\s+)?(\d+(?:\.\d+)*)[o°º]?\.?\s*(.*)$", sin_tildes(H.unescape(rotulo)), re.S | re.I)
        es_art = bool(re.fullmatch(r"\d+(?:\.\d+)*", nombre)) and anexo is None
        # título visible: párrafos centrados que siguen al ancla
        tit = rotulo
        if not es_art:
            siguientes = re.findall(r'<p class="centrado">(.*?)</p>', fr[:2500], re.S)
            extra = " ".join(plano(s).replace("\n", " ") for s in siguientes[:2] if plano(s))
            tit = re.sub(r"\s+", " ", f"{rotulo} {extra}").strip()
        if anexo in ANEXOS_SOLO_INDICE:
            u = {"id": slug(nombre), "tipo": "anexo-indice", "marco": ANEXOS_SOLO_INDICE[anexo], "titulo": tit,
                 "b": [b for b in bloques(fr[:400_000], cajas, clave) if b["t"] == "caja"][:4]}
            primer = re.search(r"<p[^>]*>(.*?)</p>", re.sub(r'<p class="centrado">.*?</p>', "", fr[:6000], flags=re.S), re.S)
            nota = plano(primer.group(1)) if primer else ""
            if nota.startswith("<"):
                u["nota"] = nota
            unidades.append(u)
            continue
        if es_art:
            num = nombre
            epi = re.sub(r"^\s*(?:<ART[IÍ]CULO>\s*)?ART[IÍ]CULO\s+[\d.]+[o°º]?\.?\s*", "", H.unescape(rotulo), flags=re.I).strip()
            if not epi and art:
                epi = art.group(2).strip()
            # el texto del artículo incluye el rótulo, que va en el encabezado
            bl = bloques(fr, cajas, clave)
            u = {"id": "a-" + num, "tipo": "art", "num": num, "titulo": epi.rstrip(". ") + ".", "b": bl}
            txt = plano(" ".join(b["h"] for b in bl if b["t"] == "txt"))
            if re.match(r"^<?\s*(Art[íi]culo|Numeral|Inciso)?\s*(derogado|INEXEQUIBLE)", txt, re.I) or \
               re.search(r"^<Art[íi]culo derogado", txt, re.I):
                u["derogado"] = True
            unidades.append(u)
        else:
            pal = sin_tildes(tit.split()[0]).upper().rstrip(".") if tit else ""
            nivel = NIVEL.get(pal, 4 if anexo else 6)
            u = {"id": slug(nombre) if not anexo or nombre.upper().startswith("ANEXO") else slug(anexo + "-" + nombre),
                 "tipo": "enc", "nivel": nivel, "titulo": tit, "anexo": anexo,
                 "b": bloques(fr, cajas, clave)}
            # los encabezados del articulado traen solo su título; el resto (anexos 3 y 5) trae texto propio
            if not anexo:
                u["b"] = [b for b in u["b"] if b["t"] == "caja"]
            unidades.append(u)
    meta = {"clave": clave, "nombre": cfg["nombre"], "fuente": BASE_COLP + cfg["archivo"] + ".htm",
            "hash": hashlib.sha1(h.encode("utf-8", "replace")).hexdigest()[:12]}
    m = re.search(r"[ÚU]ltima actualizaci[óo]n:\s*([^<\n]+)", plano(h[fin:fin + 20000] if fin > 0 else ""))
    if m and m.group(1).strip():
        meta["actualizado"] = m.group(1).strip()
    return {"meta": meta, "unidades": unidades}


def normativa():
    for clave in NORMATIVA:
        if not (FUENTE / f"{NORMATIVA[clave]['archivo']}.htm").exists():
            print(f"MTC: falta la fuente de {clave}")
            continue
        d = normativa_doc(clave)
        guardar(DATOS / f"{clave}.json", d)
        arts = [u for u in d["unidades"] if u["tipo"] == "art"]
        print(f"MTC {clave}: {len(arts)} artículos, {len(d['unidades'])} unidades")


def descargar() -> bool:
    """Baja de Colpensiones la Ley 1314 y el DUR 2420 (htm y js) y los reemplaza solo si cambió el contenido
    normativo (texto o notas), no el adorno del visor. Devuelve True si algo cambió."""
    import tempfile
    import requests
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (compatible; Tribudata.co ET concordado)"
    FUENTE.mkdir(parents=True, exist_ok=True)
    cambio = False
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for clave, cfg in NORMATIVA.items():
            ok = True
            for ext, url, minimo in (("htm", f"{BASE_COLP}{cfg['archivo']}.htm", 30_000), ("js", f"{BASE_COLP}js/{cfg['archivo']}.js", 3_000)):
                try:
                    r = s.get(url, timeout=120)
                except Exception as e:  # noqa: BLE001
                    print(f"MTC: {url}: {e}")
                    ok = False
                    break
                if not r.ok or len(r.content) < minimo:
                    print(f"MTC: {url}: HTTP {r.status_code}, {len(r.content)} bytes")
                    ok = False
                    break
                (tmp / f"{cfg['archivo']}.{ext}").write_bytes(r.content)
            if not ok:
                continue
            try:
                nuevo = normativa_doc(clave, tmp)
            except Exception as e:  # noqa: BLE001
                print(f"MTC: {clave}: no se pudo leer la versión descargada ({e})")
                continue
            arts = sum(1 for u in nuevo["unidades"] if u["tipo"] == "art")
            if arts < (15 if clave == "l1314" else 35):
                print(f"MTC: {clave}: descarga incompleta ({arts} artículos); se conserva la copia guardada")
                continue
            actual_p = DATOS / f"{clave}.json"
            actual = json.loads(actual_p.read_text(encoding="utf-8"))["unidades"] if actual_p.exists() else None
            if nuevo["unidades"] != actual:
                for ext in ("htm", "js"):
                    (FUENTE / f"{cfg['archivo']}.{ext}").write_bytes((tmp / f"{cfg['archivo']}.{ext}").read_bytes())
                cambio = True
                print(f"MTC: {cfg['nombre']} cambió en la compilación jurídica")
    return cambio


# ================================================================ índice de las compilaciones oficiales del CTCP
COMPILACIONES = [
    # clave, marco, título, url oficial (ctcp.gov.co)
    ("anexo1", "g1", "Anexo 1 del DUR 2420 de 2015 — Normas de Información Financiera para el Grupo 1",
     "/publicaciones-ctcp/compilaciones-normativas/anexo-1-del-dur-2420-de-2015-normas-de-informacion/compilacion-anexo-1-a-diciembre-31-de-2020-niif"),
    ("anexo2", "g2", "Anexo 2 del DUR 2420 de 2015 — Normas de Información Financiera para el Grupo 2 (NIIF para las Pymes)",
     "/publicaciones-ctcp/compilaciones-normativas/anexo-2-del-dur-2420-de-2015-normas-de-informacion/compilacion-anexo-2-a-diciembre-31-de-2020-niif-py"),
    ("anexo3", "g3", "Anexo 3 del DUR 2420 de 2015 — Normas de Información Financiera para el Grupo 3 (microempresas)",
     "/publicaciones-ctcp/compilaciones-normativas/anexo-3-del-dur-2420-de-2015-normas-de-informacion/compilacion-anexo-3-a-diciembre-31-de-2020-microem"),
    ("anexo4-etica", "ase", "Anexo 4 del DUR 2420 de 2015 — Código de Ética para Profesionales de la Contabilidad",
     "/publicaciones-ctcp/compilaciones-normativas/anexo-4-del-dur-2420-de-2015-codigo-de-etica-para-/compilacion-anexo-4-a-diciembre-31-de-2020-codigo"),
    ("anexo4-nisr", "ase", "Anexo 4 del DUR 2420 de 2015 — Normas Internacionales de Servicios Relacionados",
     "/publicaciones-ctcp/compilaciones-normativas/anexo-4-del-dur-2420-de-2015-norma-internacional-d/compilacion-anexo-4-a-diciembre-31-de-2020-norma-i"),
    ("anexo4-nia", "ase", "Anexo 4 del DUR 2420 de 2015 — Normas Internacionales de Auditoría",
     "/publicaciones-ctcp/compilaciones-normativas/anexo-4-del-dur-2420-de-2015-normas-internacionale/compilacion-anexo-4-a-diciembre-31-de-2020-norma-i"),
    ("anexo4-nicc", "ase", "Anexo 4 del DUR 2420 de 2015 — Normas sobre Control de Calidad",
     "/publicaciones-ctcp/compilaciones-normativas/anexo-4-del-dur-2420-de-2015-normas-sobre-control-/compilacion-anexo-4-a-diciembre-31-de-2020-norma-s"),
    ("anexo4-nier", "ase", "Anexo 4 del DUR 2420 de 2015 — Normas sobre Encargos de Revisión",
     "/publicaciones-ctcp/compilaciones-normativas/anexo-4-del-dur-2420-de-2015-normas-sobre-encargos/compilacion-anexo-4-a-diciembre-31-de-2020-normas"),
    ("anexo4-niea", "ase", "Anexo 4 del DUR 2420 de 2015 — Normas sobre otros Encargos de Aseguramiento",
     "/publicaciones-ctcp/compilaciones-normativas/anexo-x-del-dur-2420-de-2015-normas-sobre-otros-en/compilacion-anexo-4-a-diciembre-31-de-2020-otras-n"),
    ("anexo5", "liq", "Anexo 5 del DUR 2420 de 2015 — Entidades que no cumplen la hipótesis de negocio en marcha",
     "/publicaciones-ctcp/compilaciones-normativas/anexo-5-del-dur-2420-de-2015-normas-de-informacion/compilacion-anexo-5-a-diciembre-31-de-2020-entidad"),
    ("anexo6", "otr", "Anexo 6 del DUR 2420 de 2015 — Normas sobre sistema documental contable",
     "/publicaciones-ctcp/compilaciones-normativas/anexo-6-del-dur-2420-de-2015-normas-sobre-sistema-/compilacion-anexo-6-a-diciembre-31-de-2020-normas"),
]

TIT_NORMA = [
    (re.compile(r"^Marco Conceptual para la Informaci[óo]n Financiera$"), lambda m: "mc"),
    (re.compile(r"^Norma Internacional de Contabilidad (\d+)$"), lambda m: f"nic-{m.group(1)}"),
    (re.compile(r"^Norma Internacional de Informaci[óo]n Financiera (\d+)$"), lambda m: f"niif-{m.group(1)}"),
    (re.compile(r"^Interpretaci[óo]n CINIIF (\d+)$"), lambda m: f"ciniif-{m.group(1)}"),
    (re.compile(r"^Interpretaci[óo]n SIC-?\s*(\d+)$"), lambda m: f"sic-{m.group(1)}"),
    (re.compile(r"^Secci[óo]n (\d+)\b"), lambda m: f"pymes-{m.group(1)}"),
    (re.compile(r"^CAP[ÍI]TULO ([IVXL]+)\."), lambda m: f"micro-{m.group(1).lower()}"),
    (re.compile(r"^NORMA INTERNACIONAL DE AUDITOR[ÍI]A (\d+)"), lambda m: f"nia-{m.group(1)}"),
    (re.compile(r"^NORMA INTERNACIONAL DE CONTROL DE CALIDAD (\d+)"), lambda m: f"nicc-{m.group(1)}"),
    (re.compile(r"^NORMA INTERNACIONAL DE ENCARGOS DE REVISI[ÓO]N (\d+)"), lambda m: f"nier-{m.group(1)}"),
    (re.compile(r"^NORMA INTERNACIONAL DE ENCARGOS DE ASEGURAMIENTO (?:\(NIEA\) )?(\d+)"), lambda m: f"niea-{m.group(1)}"),
    (re.compile(r"^NORMA INTERNACIONAL DE SERVICIOS RELACIONADOS (\d+)"), lambda m: f"nisr-{m.group(1)}"),
    (re.compile(r"^MARCO INTERNACIONAL DE ENCARGOS DE ASEGURAMIENTO$"), lambda m: "marco-aseguramiento"),
    (re.compile(r"^PARTE ([ABC])\s*[:\-–]"), lambda m: f"etica-{m.group(1).lower()}"),
]
RE_PAR = re.compile(r"^ {0,4}((?:[A-Z]{1,3})?\d{1,3}(?:\.\d{1,3}){0,3}[A-Z]{0,2})\.?(?: {1,}|\t)(?=[\"“(¿A-ZÁÉÍÓÚÑa-z])")
RE_ENC = re.compile(r"^ {0,10}([A-ZÁÉÍÓÚÑ][^.;:,]{2,80})$")


def indice_compilacion(pdf: Path, clave: str) -> dict:
    t = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout
    paginas = t.split("\f")
    normas, actual = {}, None
    for n, p in enumerate(paginas, start=1):
        lineas = p.split("\n")
        if sum(1 for l in lineas if re.search(r"\.{6,}\s*\d+\s*$", l)) >= 3:
            continue   # página de contenido
        cuerpo = lineas[2:]   # sin el membrete
        for idx, l in enumerate(cuerpo):
            if len(l) - len(l.lstrip()) > 3 or not l.strip():
                continue
            s = re.sub(r"\s+", " ", l.strip())
            if "...." in s or len(s) > 140:
                continue
            for rx, f in TIT_NORMA:
                mm = rx.match(s)
                if not mm:
                    continue
                k = f(mm)
                if k not in normas:
                    sig = next((x.strip() for x in cuerpo[idx + 1:idx + 3] if x.strip()), "")
                    normas[k] = {"pag": n, "titulo": s, "sub": sig if len(sig) < 120 and not RE_PAR.match(sig) else "",
                                 "par": {}, "sec": []}
                    if actual and actual in normas:
                        normas[actual]["fin"] = n
                    actual = k
                break
        if not actual:
            continue
        nd = normas[actual]
        nd["fin"] = n
        previo_vacio = True
        for i, l in enumerate(lineas[2:]):
            if not l.strip():
                previo_vacio = True
                continue
            mp = RE_PAR.match(l)
            if mp:
                par = mp.group(1)
                if par not in nd["par"]:
                    nd["par"][par] = n
                previo_vacio = False
                continue
            me = RE_ENC.match(l)
            if me and previo_vacio and len(l) - len(l.lstrip()) <= 10:
                # encabezado: línea corta, aislada, seguida de un párrafo numerado
                resto = [x for x in lineas[2 + i + 1:2 + i + 4] if x.strip()]
                if resto and RE_PAR.match(resto[0]):
                    s = me.group(1).strip()
                    if not re.match(r"^(Norma|Interpretaci|Secci|CAP[ÍI]TULO|NORMA)", s) and len(s.split()) <= 12:
                        nd["sec"].append([s, RE_PAR.match(resto[0]).group(1), n])
            previo_vacio = False
    return {"paginas": len(paginas) - 1, "normas": normas}


def compilaciones(carpeta: str):
    """carpeta: PDF oficiales nombrados como <clave>.pdf (ver COMPILACIONES)."""
    out = {}
    for clave, marco, titulo, url in COMPILACIONES:
        p = Path(carpeta) / f"{clave}.pdf"
        if not p.exists():
            print("MTC: falta", p)
            continue
        ix = indice_compilacion(p, clave)
        out[clave] = {"marco": marco, "titulo": titulo, "url": CTCP + url, "corte": "31 de diciembre de 2020", **ix}
        print(f"MTC compilación {clave}: {ix['paginas']} págs., {len(ix['normas'])} normas, "
              f"{sum(len(v['par']) for v in ix['normas'].values())} párrafos")
    guardar(DATOS / "indice_compilaciones.json", out)


# ================================================================ citas norma por norma en conceptos y DOT
ROMANOS = ["", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv", "xv"]
TOK = r"(?:[A-Z]{1,2})?\d{1,3}(?:\.\d{1,3}){0,3}[A-Z]{0,2}"
LISTA = rf"{TOK}(?:\s*(?:,|y|e|o|a|al|hasta|–|-)\s*{TOK})*"
RE_STD = re.compile(r"\b(NIC|NIIF|CINIIF|IFRIC|SIC|IAS|IFRS)\s*[-–]?\s*(?:No\.?\s*|N°\s*)?(\d{1,2})(?!\d|\.\d|\s*(?:de|del)\s+(?:19|20)\d\d)\b")
RE_STD_LARGO = re.compile(r"Norma\s+Internacional\s+de\s+(Contabilidad|Informaci[óo]n\s+Financiera)\s*(?:No\.?\s*|N°\s*)?(\d{1,2})\b", re.I)
RE_PAR_ANTES = re.compile(rf"\b(?:p[áa]rrafos?|p[áa]rrs?\.|apartados?|§)\s*({LISTA})\s*(?:,\s*)?(?:de\s+(?:la|el)\s+|del\s+)?(?:la\s+)?"
                          r"(NIC|NIIF|CINIIF|SIC|NIA|Secci[óo]n)\s*[-–]?\s*(\d{1,4})\b", re.I)
RE_PAR_DESPUES = re.compile(rf"\b(NIC|NIIF|CINIIF|SIC|NIA)\s*[-–]?\s*(\d{{1,4}})\s*(?:\([^)]{{0,25}}\)\s*)?(?:,\s*|\s+)(?:en\s+(?:el|los|sus)\s+)?(?:p[áa]rrafos?|p[áa]rrs?\.?|p\.|apartados?)\s*({LISTA})", re.I)
RE_PAR_PUNTO = re.compile(r"\b(NIC|NIIF)\s*(\d{1,2})\.(\d{1,3}[A-Z]{0,2})\b")
RE_SECCION = re.compile(r"\bSecci[óo]n\s+(\d{1,2})\b(?!\.\d)")
RE_PAR_PYMES = re.compile(r"\b(?:p[áa]rrafos?|p[áa]rrs?\.|numerales?)\s*((?:[1-9]|[1-2]\d|3[0-5])\.\d{1,3}[A-Z]{0,2}(?:\s*(?:,|y|a|al|–|-)\s*(?:\d{1,2}\.)?\d{1,3}[A-Z]{0,2})*)", re.I)
RE_ASE = re.compile(r"\b(NIA|ISA|NICC|ISQC|NIER|ISRE|NIEA|ISAE|NISR|ISRS)\s*[-–]?\s*(\d{1,4})\b")
RE_ART_2420 = re.compile(r"\bart[íi]culos?\s+((?:\d+\.){2,}\d+(?:\s*(?:,|y|e|a|al)\s*(?:\d+\.){2,}\d+)*)\.?\s*(?:,\s*)?(?:\w+\s+){0,6}?(?:del?\s+)?(?:Decreto|DUR|D\.U\.R\.?)\s*(?:[ÚU]nico\s+Reglamentario\s*)?(?:N[°oº.]*\s*|n[úu]mero\s*)?2420", re.I)
RE_ART_1314 = re.compile(r"\bart[íi]culos?\s+(\d{1,2}(?:\s*[°oº])?(?:\s*(?:,|y|e|a)\s*\d{1,2}[°oº]?)*)\s*(?:,\s*)?(?:\w+\s+){0,4}?(?:de\s+la\s+)?Ley\s+1314", re.I)
RE_MICRO = re.compile(r"microempresa|Grupo\s+3\b|Decreto\s+2706|Anexo\s+(?:N[°o.]*\s*)?3\b", re.I)
RE_PYMES = re.compile(r"Pymes|PYMES|NIIF\s+para\s+(?:las\s+)?(?:peque|PYME)|Grupo\s+2\b|Decreto\s+3022|Anexo\s+(?:N[°o.]*\s*)?2\b", re.I)
RE_PLENAS = re.compile(r"NIIF\s+plenas|Grupo\s+1\b|Decreto\s+2784|Anexo\s+(?:N[°o.]*\s*)?1\b|NIC\s+\d", re.I)
RE_LIQ = re.compile(r"negocio\s+en\s+marcha|valor\s+neto\s+de\s+liquidaci[óo]n|Decreto\s+2101|Anexo\s+(?:N[°o.]*\s*)?5\b", re.I)
RE_ETICA = re.compile(r"C[óo]digo\s+de\s+[ÉE]tica", re.I)
OTRAS_NOMBRES = [
    ("d2649", re.compile(r"Decreto\s+(?:Reglamentario\s+)?2649\s+de\s+1993", re.I)),
    ("d2650", re.compile(r"Decreto\s+2650\s+de\s+1993", re.I)),
    ("doc", re.compile(r"Anexo\s+(?:N[°o.]*\s*)?6\s*-?\s*2019|sistema\s+documental\s+contable", re.I)),
]
OTRAS_REF = [
    ("Ley 43 de 1990", re.compile(r"Ley\s+43\s+de\s+1990", re.I)),
    ("Código de Comercio", re.compile(r"C[óo]digo\s+de\s+Comercio", re.I)),
    ("Ley 222 de 1995", re.compile(r"Ley\s+222\s+de\s+1995", re.I)),
    ("Ley 675 de 2001 (propiedad horizontal)", re.compile(r"Ley\s+675\s+de\s+2001", re.I)),
    ("Estatuto Tributario", re.compile(r"Estatuto\s+Tributario", re.I)),
    ("Ley 79 de 1988 (cooperativas)", re.compile(r"Ley\s+79\s+de\s+1988", re.I)),
    ("Decreto 1074 de 2015", re.compile(r"Decreto\s+1074\s+de\s+2015", re.I)),
    ("Resolución CGN (régimen de contabilidad pública)", re.compile(r"Contadur[íi]a\s+General\s+de\s+la\s+Naci[óo]n|\bCGN\b", re.I)),
]
PREF = {"nic": "nic", "ias": "nic", "niif": "niif", "ifrs": "niif", "ciniif": "ciniif", "ifric": "ciniif", "sic": "sic",
        "nia": "nia", "isa": "nia", "nicc": "nicc", "isqc": "nicc", "nier": "nier", "isre": "nier", "niea": "niea", "isae": "niea",
        "nisr": "nisr", "isrs": "nisr"}


def _tokens(lista: str) -> list:
    """'15, 16 y 30 a 35' -> ['15', '16', '30–35']"""
    out = []
    partes = re.split(r"\s*(?:,|\by\b|\be\b|\bo\b)\s*", lista)
    for p in partes:
        p = p.strip()
        r = re.match(rf"({TOK})\s*(?:\ba\b|\bal\b|\bhasta\b|–|-)\s*({TOK})$", p)
        if r:
            out.append(f"{r.group(1)}–{r.group(2)}")
        elif re.fullmatch(TOK, p):
            out.append(p)
    return out


def citas(texto: str, catalogo: dict) -> dict:
    """Citas del marco técnico en un texto: {'normas': {clave: [párrafos]}, 'd2420': [...], 'l1314': [...], 'otras': [...]}."""
    t = re.sub(r"\s+", " ", texto)
    normas: dict = {}

    def add(k, pars=()):
        if k not in catalogo:
            return
        s = normas.setdefault(k, [])
        for p in pars:
            if p not in s and len(s) < 25:
                s.append(p)
    pymes = len(RE_PYMES.findall(t))
    micro = len(RE_MICRO.findall(t))
    for m in RE_STD.finditer(t):
        add(f"{PREF[m.group(1).lower()]}-{int(m.group(2))}")
    for m in RE_STD_LARGO.finditer(t):
        add(("nic" if m.group(1).lower().startswith("contab") else "niif") + f"-{int(m.group(2))}")
    for m in RE_PAR_ANTES.finditer(t):
        tipo = sin_tildes(m.group(2)).lower()
        num = int(m.group(3))
        if tipo == "seccion":
            add(f"pymes-{num}", _tokens(m.group(1)))
        else:
            add(f"{PREF.get(tipo, tipo)}-{num}", _tokens(m.group(1)))
    for m in RE_PAR_DESPUES.finditer(t):
        add(f"{PREF[m.group(1).lower()]}-{int(m.group(2))}", _tokens(m.group(3)))
    for m in RE_PAR_PUNTO.finditer(t):
        add(f"{PREF[m.group(1).lower()]}-{int(m.group(2))}", [m.group(3)])
    for m in RE_ASE.finditer(t):
        add(f"{PREF[m.group(1).lower()]}-{int(m.group(2))}")
    if RE_ETICA.search(t):
        for p in re.findall(r"[Ss]ecci[óo]n\s+(\d{3})\b", t):
            add({"1": "etica-a", "2": "etica-b", "3": "etica-c"}.get(p[0], ""), [p])
        if not any(k.startswith("etica") for k in normas):
            add("etica-a")
    if "marco conceptual" in t.lower():
        add("mc", [x for m in re.finditer(rf"p[áa]rrafos?\s*({LISTA})\s*(?:,\s*)?del\s+Marco\s+Conceptual", t, re.I) for x in _tokens(m.group(1))])
    # NIIF para las Pymes: secciones y párrafos decimales (17.15) — solo si el concepto trata del Grupo 2
    if pymes >= max(1, micro):
        for m in RE_SECCION.finditer(t):
            n = int(m.group(1))
            ctx = t[max(0, m.start() - 160):m.end() + 160]
            if 1 <= n <= 35 and (RE_PYMES.search(ctx) or pymes >= 2) and not re.search(r"Secci[óo]n\s+\d+\s+del\s+(?:Cap[íi]tulo|T[íi]tulo|Decreto|Libro)", ctx, re.I):
                add(f"pymes-{n}")
        for m in RE_PAR_PYMES.finditer(t):
            ctx = t[max(0, m.start() - 60):m.end() + 60]
            if re.search(r"Marco\s+Conceptual|microempresa|Anexo\s+3", ctx, re.I):
                continue
            for p in _tokens(m.group(1)):
                mm = re.match(r"(\d+)\.", p)
                sec = int(mm.group(1)) if mm else 0
                if 1 <= sec <= 35:
                    add(f"pymes-{sec}", [p])
    # Microempresas (Anexo 3): capítulos y numerales
    if micro:
        add_micro = False
        for m in re.finditer(r"Cap[íi]tulo\s+([IVX]{1,4}|\d{1,2})\b", t):
            ctx = t[max(0, m.start() - 200):m.end() + 200]
            if RE_MICRO.search(ctx):
                c = m.group(1)
                n = int(c) if c.isdigit() else (ROMANOS.index(c.lower()) if c.lower() in ROMANOS else 0)
                if 1 <= n <= 15:
                    add(f"micro-{ROMANOS[n]}")
                    add_micro = True
        for m in re.finditer(r"\b(?:numerales?|p[áa]rrafos?)\s*((?:1[0-5]|[1-9])\.\d{1,2}(?:\s*(?:,|y|a|al)\s*(?:1[0-5]|[1-9])\.\d{1,2})*)", t, re.I):
            ctx = t[max(0, m.start() - 160):m.end() + 160]
            if RE_MICRO.search(ctx) and not RE_PYMES.search(ctx):
                for p in _tokens(m.group(1)):
                    mm = re.match(r"(\d+)\.", p)
                    n = int(mm.group(1)) if mm else 0
                    if 1 <= n <= 15:
                        add(f"micro-{ROMANOS[n]}", [p])
                        add_micro = True
        if not add_micro and micro >= 2 and re.search(r"(?:Norma\s+de\s+Informaci[óo]n\s+Financiera\s+para\s+(?:las\s+)?microempresas|Grupo\s+3)", t, re.I):
            add("micro-i")
    if RE_LIQ.search(t) and re.search(r"liquidaci[óo]n|Anexo\s+5|2101", t, re.I):
        add("liq")
    for k, rx in OTRAS_NOMBRES:
        if rx.search(t):
            add(k)
    arts = []
    for m in RE_ART_2420.finditer(t):
        for a in re.findall(r"(?:\d+\.){2,}\d+", m.group(1)):
            if a not in arts:
                arts.append(a)
    l1314 = []
    for m in RE_ART_1314.finditer(t):
        for a in re.findall(r"\d{1,2}", m.group(1)):
            if a not in l1314 and 1 <= int(a) <= 17:
                l1314.append(a)
    otras = [n for n, rx in OTRAS_REF if rx.search(t)]
    marcos = sorted({catalogo[k]["marco"] for k in normas})
    if not normas:
        if re.search(r"Ley\s+1314|Decreto\s+(?:[ÚU]nico\s+Reglamentario\s+)?2420", t, re.I):
            marcos = ["ley"]
    return {"normas": normas, "d2420": arts, "l1314": l1314, "otras": otras, "marcos": marcos}


# ================================================================ fichas de conceptos y orientaciones técnicas
def _catalogo() -> dict:
    import mtc_catalogo
    return mtc_catalogo.construir(json.loads((DATOS / "indice_compilaciones.json").read_text(encoding="utf-8")))


def _sin_formulas(t: str) -> str:
    import ctcp
    parr = re.split(r"\n\s*\n", t)
    return "\n\n".join(p for p in parr if not ctcp.RE_FORMULA.search(p[:300]))


def _oraciones(t: str, limite: int) -> str:
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= limite:
        return t
    corte = t[:limite]
    i = max(corte.rfind(". "), corte.rfind("; "))
    return (corte[:i + 1] if i > limite * 0.5 else corte.rsplit(" ", 1)[0] + " …").strip()


def tesis_de(m: dict, t: str) -> str:
    """Tesis del concepto: el resumen oficial del CTCP; si no lo hay, el resumen o la conclusión del documento."""
    import ctcp
    r = re.sub(r"\s+", " ", m.get("r", "")).strip()
    if len(r) > 40:
        return r
    if not t.strip():
        return ""
    s = ctcp.secciones(t)
    for k in ("res", "concl"):
        if s.get(k) and len(ctcp._limpio(s[k])) > 60:
            return _oraciones(ctcp._limpio(s[k]), 700)
    return ""


def advertencias(normas: dict, cat: dict) -> list:
    out = []
    for k in normas:
        n = cat.get(k)
        if n and n.get("estado") in ("s", "pa"):
            r = cat.get(n.get("reemplazo") or "", {})
            nota = n.get("nota", "")
            corta = re.split(r"(?<=[a-z0-9)])\.\s", nota)[0].rstrip(".") + "." if nota else ""
            out.append([k, n["sigla"], corta, r.get("sigla", "")])
    return out


def _ids_ctcp(meta: list) -> list:
    """Mismos identificadores que scripts/ctcp.py (t-<año>-<número>, con sufijo si el CTCP repitió el consecutivo)."""
    import ctcp
    vistos, grupos = set(), {}
    for m in meta:
        g = ctcp.guid(m)
        if re.search(r"CONSECUTIVO", m.get("t", ""), re.I) or g in vistos:
            continue
        vistos.add(g)
        grupos.setdefault(ctcp.id_de(m["y"], m["n"]), []).append(m)
    out = []
    for base, ms in grupos.items():
        ms.sort(key=lambda m: (ctcp.fecha_iso(m.get("f", "")), ctcp.guid(m)))
        for k, m in enumerate(ms):
            out.append((base if k == 0 else f"{base}-{k + 1}", m["n"] if k == 0 else f"{m['n']}-{k + 1}", m))
    return out


def ficha_mtc(cid: str, num: str, m: dict, t: str, cat: dict, tipo: str = "") -> dict:
    import ctcp
    limpio = _sin_formulas(t) if t else ""
    c = citas(limpio + " " + m.get("t", "") + " " + m.get("r", ""), cat)
    s = ctcp.secciones(t) if t else {}
    tema = re.sub(r"\s+", " ", m.get("t", "")).strip()
    f = {
        "r": (f"{tipo} {num}" if tipo else f"Concepto CTCP {num} de {m['y']}"),
        "t": tema, "f": fecha_larga(ctcp.fecha_iso(m.get("f", ""))), "fi": ctcp.fecha_iso(m.get("f", "")),
        "rad": f"{m['y']}-{num}" if not tipo else num, "rs": tesis_de(m, t),
        "cs": _oraciones(ctcp.extracto(s.get("cons", ""), 600), 450) if s.get("cons") else "",
        "x": _oraciones(ctcp.extracto(s.get("concl") or s.get("resp", "") or limpio, 1400), 1100) if t else "",
        "po": ctcp.ponente(t) if t else "",
        "u": (CTCP + m["g"]) if m.get("g", "").startswith("/") else m.get("g", ""),
        "n": [[k, cat[k]["sigla"], cat[k]["nombre"], p] for k, p in c["normas"].items()],
        "a": c["d2420"], "l": c["l1314"], "o": c["otras"], "m": c["marcos"],
        "w": advertencias(c["normas"], cat), "tx": bool(t.strip()),
    }
    if not f["rs"] and f.get("x"):
        f["rs"] = _oraciones(f["x"], 480)
        f["rx"] = True          # tesis tomada del texto de la respuesta (el CTCP no publicó resumen)
    if tipo:
        f["ti"] = tipo
    if re.search(r"traslad\w*\s+(?:por\s+falta\s+de\s+competencia|a\s+la\s+DIAN)|falta\s+de\s+competencia", tema + " " + m.get("r", ""), re.I):
        f["tr"] = True
    return {k: v for k, v in f.items() if v not in ("", [], None, False)}


MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def fecha_larga(iso: str) -> str:
    mm = re.match(r"(\d{4})-(\d{2})-(\d{2})", iso or "")
    return f"{int(mm.group(3))} de {MESES[int(mm.group(2)) - 1]} de {mm.group(1)}" if mm else ""


def dots(lote: str):
    """PDF de los DOT/DOP (lote JSON del navegador con b64) -> data/mtc/dot_txt/<tipo><num>.txt.gz"""
    import base64
    import ctcp
    dest = DATOS / "dot_txt"
    dest.mkdir(parents=True, exist_ok=True)
    for x in json.load(open(lote, encoding="utf-8")):
        mm = re.match(r"(DOT|DOP)\s+(\d+)", x.get("tit", ""))
        if not mm or "b64" not in x:
            continue
        t, _ = ctcp.a_texto(base64.b64decode(x["b64"]))
        (dest / f"{mm.group(1).lower()}{mm.group(2)}.txt.gz").write_bytes(gzip.compress(t.encode("utf-8")))
        guardar(dest / f"{mm.group(1).lower()}{mm.group(2)}.json", {"u": x["u"], "tit": x["tit"].replace(" Leer más", "")})
        print(mm.group(0), len(t))


def conceptos(desde: int = 2014):
    import ctcp
    import mtc_catalogo
    cat = _catalogo()
    meta = json.loads((RAIZ / "data" / "ctcp_meta.json").read_text(encoding="utf-8"))
    por_anio, por_norma, por_art, por_ley = {}, {}, {}, {}
    n_txt = 0
    for cid, num, m in _ids_ctcp(meta):
        if int(m["y"]) < desde:
            continue
        p = ctcp.TXT / f"{ctcp.guid(m)}.txt.gz"
        t = gzip.decompress(p.read_bytes()).decode("utf-8") if p.exists() else ""
        n_txt += bool(t.strip())
        f = ficha_mtc(cid, num, m, t, cat)
        por_anio.setdefault(int(m["y"]), {})[cid] = f
    # documentos de orientación técnica y pedagógica
    for tipo, tabla, pref in (("Orientación técnica", mtc_catalogo.DOTS, "dot"), ("Orientación pedagógica", mtc_catalogo.DOPS, "dop")):
        for num, (tit, anio, marcos) in tabla.items():
            p = DATOS / "dot_txt" / f"{pref}{num}.txt.gz"
            info_p = DATOS / "dot_txt" / f"{pref}{num}.json"
            t = gzip.decompress(p.read_bytes()).decode("utf-8") if p.exists() else ""
            info = json.loads(info_p.read_text(encoding="utf-8")) if info_p.exists() else {}
            cid = f"t-{anio}-{pref}{num}"
            m = {"y": int(anio), "n": num, "f": "", "t": tit, "g": info.get("u", f"{CTCP}/publicaciones-ctcp/orientaciones-tecnicas"), "r": ""}
            f = ficha_mtc(cid, f"{pref.upper()} {num}", m, t, cat, tipo=tipo)
            f["r"] = f"{tipo} No. {num} del CTCP"
            f["rad"] = f"{pref.upper()} {num}"
            f["m"] = sorted(set(f.get("m", [])) | set(marcos))
            intro = re.split(r"\n\s*(?:Introducci[óo]n|INTRODUCCI[ÓO]N|Objetivo|OBJETIVO)\s*\n", t)
            if len(intro) > 1:
                f["x"] = _oraciones(ctcp.extracto(intro[1], 1400), 1100)
            f["rs"] = f"Documento de {tipo.lower()} No. {num} del Consejo Técnico de la Contaduría Pública: {tit}."
            f.pop("cs", None)
            por_anio.setdefault(int(anio), {})[cid] = f
    # índices inversos: norma -> conceptos (con párrafos), artículo -> conceptos
    for anio, d in por_anio.items():
        for cid, f in d.items():
            for k, _s, _n, pars in f.get("n", []):
                por_norma.setdefault(k, []).append([cid, pars])
            for a in f.get("a", []):
                por_art.setdefault(a, []).append(cid)
            for a in f.get("l", []):
                por_ley.setdefault(a, []).append(cid)
    clave_orden = lambda cid: (-int(cid.split("-")[1]), cid)
    for d in (por_norma, por_art, por_ley):
        for k in d:
            d[k].sort(key=lambda x: clave_orden(x[0] if isinstance(x, list) else x))
    destino = DATOS / "conceptos"
    destino.mkdir(parents=True, exist_ok=True)
    for viejo in destino.glob("*.json"):
        viejo.unlink()
    for anio, d in por_anio.items():
        guardar(destino / f"{anio}.json", d)
    guardar(DATOS / "por_norma.json", {"normas": por_norma, "d2420": por_art, "l1314": por_ley})
    guardar(DATOS / "catalogo.json", cat)
    total = sum(len(d) for d in por_anio.values())
    con = sum(1 for d in por_anio.values() for f in d.values() if f.get("n"))
    print(f"MTC: {total} fichas ({n_txt} con texto); {con} citan normas del marco técnico; {len(por_norma)} normas citadas")


if __name__ == "__main__":
    orden = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if orden == "normativa":
        normativa()
    elif orden == "compilaciones":
        compilaciones(sys.argv[2])
    elif orden == "descargar":
        print("cambió" if descargar() else "sin cambios")
    elif orden == "dots":
        dots(sys.argv[2])
    elif orden == "conceptos":
        conceptos()
    elif orden == "todo":
        normativa()
        conceptos()
