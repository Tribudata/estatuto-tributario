"""
Estatuto propio de Tribudata.co.

La versión que se publica en estatuto.tribudata.co (premium) y en estatuto.estudioypracticataci.com (gratuita)
no toma el texto directamente del normograma: lo toma de la copia de trabajo de la carpeta contenido/.

  contenido/<doc>/<n>.md        texto propio de cada artículo (doc = et, dur, r227). Encabezado entre líneas ---
                                con número y epígrafe; el cuerpo es el texto en HTML (o Markdown, si no empieza con <).
  contenido/normas/<slug>.md    páginas propias de leyes, decretos y resoluciones (ver normas_propias()).
  contenido/formulas/<img>.html texto propio que reemplaza una fórmula o tabla que el normograma muestra como imagen.
  contenido/_base/<doc>.json    texto oficial (ya limpio) con el que se sincronizó por última vez cada artículo.

La sincronización automática nunca cambia contenido/<doc>/: compara el texto oficial vigente con la base y
produce el reporte de diferencias (solo en la versión completa, que es privada). Los cambios se llevan a la
copia propia con scripts/aplicar_cambio.py, y solo entonces se publican y se anuncian (correo y Telegram).
"""
import difflib
import hashlib
import html as H
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CONT = RAIZ / "contenido"
BASE = CONT / "_base"
CAMBIOS_PROPIOS = RAIZ / "data" / "cambios_propios.json"
DOCS_PROPIOS = ("et", "dur", "r227")
BOGOTA = timezone(timedelta(hours=-5))

# notas del editor dentro del texto: <Artículo modificado por …>, <Inciso INEXEQUIBLE>, <Ver Notas del Editor>…
# Empiezan con letra o asterisco y no cruzan celdas ni párrafos (en las tablas, "&lt;1.090" y "&gt;20.000" son rangos).
RE_NOTA = re.compile(r"&lt;([A-Za-zÁÉÍÓÚáéíóúÑñ*¿](?:(?!&lt;|&gt;|</?(?:td|tr|th|p|table|li|div)\b)[\s\S]){0,1200}?)&gt;")
# palabras propias de las notas del editor; si no aparece ninguna, lo que va entre <> es un término sustituto y se conserva
RE_NOTA_EDITOR = re.compile(
    r"modificad|adicionad|derogad|sustituid|subrogad|corregid|exequible|inexequible|\bver\b|notas?\b|fuente|texto|jurisprudencia|"
    r"apartes?\b|inciso|par[áa]grafo|numeral|literal|art[íi]culo|expresi[óo]n|frase|ajuste|agot[óo]|vigencia|pr[óo]rroga|declarad|"
    r"subrayad|tachad|suspendid|concordancia|compilad|original|reglamentad|aclarad|derogatoria|nulidad|nulo\b|decreto|ley\b", re.I)
# encabezados del editor que encierran etiquetas (no caben en RE_NOTA) y la referencia a la fuente compilada
RE_NOTA_LARGA = re.compile(r"&lt;(?:(?!&lt;)[\s\S]){0,1500}?El nuevo texto es el siguiente:\s*&gt;", re.I)
RE_FUENTE = re.compile(r"&lt;Fuente original compilada:[^<]{0,120}?Art(?:[íi]culo|\.)(?:\s|&nbsp;)*(?:<a\b[^>]*>)?[\w-]+(?:</a>)?\.?(?:\s*&gt;)?", re.I)
# notas que cruzan celdas o párrafos (<Ítem adicionado … por el artículo …>): se quita el texto y se conservan las etiquetas
RE_NOTA_CRUZA = re.compile(r"&lt;(?=(?:Ítem|&Iacute;tem|Item|Inciso|Anexo|Art[íi]culo|Art&iacute;culo|Par[áa]grafo|Par&aacute;grafo|Numeral|Literal|"
                           r"Consultar|Fuente|Ver|Texto|Aparte|Tabla|Columna|Fila|Frase)\b)(?:(?!&lt;)[\s\S]){0,900}?&gt;")
RE_EXTERNO = re.compile(r'<a\b[^>]*href="https?://[^"]*"[^>]*>([\s\S]*?)</a>', re.I)
RE_NOTA_PIE = re.compile(r'<a\b[^>]*href="et:nota/[^"]*"[^>]*>[\s\S]*?</a>', re.I)
RE_IMG = re.compile(r'<img\b[^>]*src="([^"]+)"[^>]*>', re.I)
RE_ENTIDAD = re.compile(r"&(#\d+|#x[0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]+);")


def _entidades(h: str) -> str:
    """Entidades HTML a caracteres legibles (más fácil de editar), salvo &lt; &gt; &amp; &quot;."""
    def rep(m):
        ent = m.group(0)
        if m.group(1) in ("lt", "gt", "amp", "quot"):
            return ent
        c = H.unescape(ent)
        return ent if c in "<>&\"" or c == ent else c
    return RE_ENTIDAD.sub(rep, h)


def formula_propia(nombre: str) -> str:
    f = CONT / "formulas" / (nombre.rsplit(".", 1)[0] + ".html")
    return f.read_text(encoding="utf-8").strip() if f.exists() else ""


def limpiar(html: str) -> str:
    """Texto oficial de un bloque, sin el material del editor del normograma."""
    def nota(m):
        plano = H.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
        return "" if RE_NOTA_EDITOR.search(plano) else m.group(1)
    h = html
    for _ in range(4):                                  # notas anidadas: <Anexo sustituido … <ANEXO> del Decreto …>
        h2 = RE_NOTA.sub(nota, h)
        if h2 == h:
            break
        h = h2
    h = RE_NOTA_LARGA.sub("", h)
    h = RE_FUENTE.sub("", h)
    h = RE_NOTA_CRUZA.sub(lambda m: "".join(re.findall(r"<[^>]+>", m.group(0))), h)
    h = RE_NOTA_PIE.sub("", h)
    h = RE_EXTERNO.sub(r"\1", h)                       # los enlaces al normograma quedan como texto

    def img(m):     # marca estable: la transcripción propia (contenido/formulas/) se pone al publicar, con con_formulas()
        nombre = m.group(1).split("/")[-1]
        return f'<span class="formula-pendiente" data-img="{H.escape(nombre)}">[Fórmula en transcripción]</span>'
    h = RE_IMG.sub(img, h)
    h = re.sub(r'\s+(class|style)="(?:i_aj|b_aj|u_aj)"', "", h)
    h = re.sub(r"<span>\s*</span>", "", h)
    h = re.sub(r"<p>\s*(?:&nbsp;|\s)*</p>", "", h)
    h = re.sub(r"[ \t]{2,}", " ", h)
    h = re.sub(r"\s+(</p>|</li>|</td>)", r"\1", h)
    h = _entidades(h)
    return re.sub(r"&lt;(?=[A-Za-zÁÉÍÓÚáéíóú][^&<]*</p>)", "", h).strip()   # sustituto sin cierre: queda el término


def texto_oficial(a) -> str:
    """Texto oficial limpio de un artículo (todos sus bloques de texto, un bloque por línea)."""
    partes = [limpiar(b["html"]) for b in a["bloques"] if b["tipo"] == "texto"]
    return "\n".join(p for p in partes if p)


def huella(t: str) -> str:
    return hashlib.sha1(re.sub(r"\s+", " ", t).strip().encode("utf-8")).hexdigest()[:16]


def nombre(aid: str, prefijo: str) -> str:
    return aid[len(prefijo):]


# ------------------------------------------------------------------ archivos de la copia propia
def escribir_articulo(doc: str, prefijo: str, a: dict, cuerpo: str):
    carpeta = CONT / doc
    carpeta.mkdir(parents=True, exist_ok=True)
    cab = f'---\nid: {a["id"]}\nnumero: "{a["numero"]}"\nepigrafe: {json.dumps(a.get("epigrafe", ""), ensure_ascii=False)}\n---\n'
    (carpeta / f"{nombre(a['id'], prefijo)}.md").write_text(cab + cuerpo + "\n", encoding="utf-8")


def leer_md(p: Path) -> tuple[dict, str]:
    t = p.read_text(encoding="utf-8")
    meta = {}
    if t.startswith("---"):
        fin = t.find("\n---", 3)
        if fin > 0:
            for ln in t[3:fin].strip().splitlines():
                if ":" in ln:
                    k, v = ln.split(":", 1)
                    v = v.strip()
                    try:
                        v = json.loads(v)
                    except ValueError:
                        pass
                    meta[k.strip()] = v
            t = t[fin + 4:]
    return meta, t.strip()


RE_PENDIENTE = re.compile(r'<span class="formula-pendiente" data-img="([^"]+)">[^<]*</span>')
RE_PENDIENTE_P = re.compile(r'<p(?:\s[^>]*)?>\s*(<span class="formula-pendiente" data-img="[^"]+">[^<]*</span>)\s*</p>')


def con_formulas(h: str) -> str:
    """Pone las transcripciones propias de contenido/formulas/ donde el texto aún dice «[Fórmula en transcripción]».
    Una tabla, gráfica o fórmula aparte que ocupa sola un párrafo reemplaza el párrafo completo."""
    if "formula-pendiente" not in h:
        return h
    def bloque(m):
        f = formula_propia(RE_PENDIENTE.match(m.group(1)).group(1))
        return f if f.lstrip().startswith(("<table", "<div", "<figure", "<!--")) else (m.group(0).replace(m.group(1), f) if f else m.group(0))
    h = RE_PENDIENTE_P.sub(bloque, h)
    return RE_PENDIENTE.sub(lambda m: formula_propia(m.group(1)) or m.group(0), h)


def a_html(cuerpo: str) -> str:
    """El cuerpo de un archivo propio en HTML: si ya es HTML se deja; si es Markdown se convierte."""
    if not cuerpo or cuerpo.lstrip().startswith("<"):
        return con_formulas(cuerpo)
    try:
        import markdown
        return markdown.markdown(cuerpo, extensions=["tables", "sane_lists"])
    except ImportError:  # sin la librería: párrafos simples
        return "".join(f"<p>{H.escape(p).replace(chr(10), '<br>')}</p>" for p in re.split(r"\n\s*\n", cuerpo) if p.strip())


def cargar_propio(doc: str, prefijo: str) -> dict:
    """{id: {"html": …, "meta": {…}}} de la copia propia de un documento."""
    out = {}
    carpeta = CONT / doc
    if not carpeta.exists():
        return out
    for p in carpeta.glob("*.md"):
        if p.name.startswith("_") or p.name.endswith(".oficial.md"):
            continue
        meta, cuerpo = leer_md(p)
        aid = meta.get("id") or prefijo + p.stem
        out[aid] = {"html": a_html(cuerpo), "crudo": cuerpo, "meta": meta}
    return out


def cargar_base(doc: str) -> dict:
    f = BASE / f"{doc}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def guardar_base(doc: str, base: dict):
    BASE.mkdir(parents=True, exist_ok=True)
    (BASE / f"{doc}.json").write_text(json.dumps(dict(sorted(base.items())), ensure_ascii=False, indent=0), encoding="utf-8")


def crear_copia_base(docs: dict, prefijos: dict, forzar: bool = False) -> dict:
    """Primera copia: escribe contenido/<doc>/ y la base desde el texto oficial limpio. No sobrescribe archivos
    existentes salvo con forzar=True. Devuelve {doc: número de artículos escritos}."""
    n = {}
    for doc in DOCS_PROPIOS:
        if doc not in docs:
            continue
        base = cargar_base(doc)
        n[doc] = 0
        for a in docs[doc]["articulos"]:
            oficial = texto_oficial(a)
            destino = CONT / doc / f"{nombre(a['id'], prefijos[doc])}.md"
            if forzar or not destino.exists():
                escribir_articulo(doc, prefijos[doc], a, oficial)
                n[doc] += 1
            base.setdefault(a["id"], oficial)
        guardar_base(doc, base)
        for parte in ("preliminar", "final"):        # encabezado, considerandos y disposiciones finales
            destino = CONT / doc / f"_{parte}.md"
            if forzar or not destino.exists():
                cuerpo = "\n".join(x for x in (limpiar(b["html"]) for b in docs[doc].get(parte, []) if b["tipo"] == "texto") if x)
                destino.write_text(f"---\nparte: {parte}\n---\n{cuerpo}\n", encoding="utf-8")
    return n


def parte_propia(doc: str, parte: str) -> str:
    f = CONT / doc / f"_{parte}.md"
    return a_html(leer_md(f)[1]) if f.exists() else ""


# ------------------------------------------------------------------ diferencias con el normograma
def diferencias(docs: dict, prefijos: dict) -> list:
    """Artículos cuyo texto oficial cambió desde la última vez que se llevó a la copia propia, más los
    artículos nuevos o retirados del normograma. Cada elemento: {doc, id, numero, epigrafe, estado, base, oficial, propio}."""
    out = []
    for doc in DOCS_PROPIOS:
        if doc not in docs:
            continue
        base = cargar_base(doc)
        propio = cargar_propio(doc, prefijos[doc])
        vistos = set()
        for a in docs[doc]["articulos"]:
            vistos.add(a["id"])
            oficial = texto_oficial(a)
            if a["id"] not in base:
                out.append({"doc": doc, "id": a["id"], "numero": a["numero"], "epigrafe": a.get("epigrafe", ""),
                            "estado": "nuevo", "base": "", "oficial": oficial, "propio": ""})
            elif huella(base[a["id"]]) != huella(oficial):
                out.append({"doc": doc, "id": a["id"], "numero": a["numero"], "epigrafe": a.get("epigrafe", ""),
                            "estado": "modificado", "base": base[a["id"]], "oficial": oficial,
                            "propio": propio.get(a["id"], {}).get("crudo", "")})
        for aid in sorted(set(base) - vistos):
            out.append({"doc": doc, "id": aid, "numero": nombre(aid, prefijos[doc]), "epigrafe": "",
                        "estado": "retirado", "base": base[aid], "oficial": "", "propio": propio.get(aid, {}).get("crudo", "")})
    return out


def _palabras(h: str) -> list:
    t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", h.replace("</p>", " ¶ ")))).strip()
    return t.split(" ") if t else []


def diff_html(antes: str, despues: str) -> str:
    """Comparación palabra por palabra: lo quitado tachado en rojo, lo agregado resaltado en verde."""
    a, b = _palabras(antes), _palabras(despues)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            seg = a[i1:i2]
            out.append(H.escape(" ".join(seg if len(seg) < 60 else seg[:25] + ["…"] + seg[-25:])))
        if op in ("delete", "replace"):
            out.append(f'<del>{H.escape(" ".join(a[i1:i2]))}</del>')
        if op in ("insert", "replace"):
            out.append(f'<ins>{H.escape(" ".join(b[j1:j2]))}</ins>')
    return " ".join(out).replace(" ¶ ", "<br>").replace("¶", "<br>")


# ------------------------------------------------------------------ novedades de la versión propia
DETALLE_PROPIO = RAIZ / "data" / "cambios_detalle_propio"


def plano(h: str) -> str:
    """Texto plano de un HTML propio (un párrafo por línea), como el campo 'texto' de los artículos."""
    t = re.sub(r"</(p|li|tr|h\d)>", "\n", h, flags=re.I)
    t = H.unescape(re.sub(r"<[^>]+>", " ", t))
    return "\n".join(re.sub(r"[ \t\u00a0]+", " ", ln).strip() for ln in t.splitlines() if ln.strip())


def registrar_cambio(aid: str, tipo: str, antes_html: str, despues_html: str, fecha: str | None = None) -> str:
    """Anota en data/cambios_propios.json que un artículo de la copia propia cambió (tipo: nuevos | modificados |
    eliminados) y guarda qué cambió en data/cambios_detalle_propio/<fecha>.json. Los cambios del mismo día que aún no
    se han anunciado se juntan en una sola entrada. Devuelve la fecha de la entrada."""
    from diferencias import diff_texto, slug_fecha
    lst = json.loads(CAMBIOS_PROPIOS.read_text(encoding="utf-8")) if CAMBIOS_PROPIOS.exists() else []
    ahora = datetime.now(BOGOTA)
    fecha = fecha or ahora.strftime("%Y-%m-%d %H:%M")
    estado = _estado_envio()
    actual = lst[0] if lst and lst[0]["fecha"][:10] == fecha[:10] and lst[0]["fecha"] > estado else None
    if actual is None:
        actual = {"fecha": fecha, "nuevos": [], "modificados": [], "eliminados": [], "propio": True}
        lst.insert(0, actual)
    for k in ("nuevos", "modificados", "eliminados"):
        if aid in actual[k]:
            actual[k].remove(aid)
    actual[tipo].append(aid)
    CAMBIOS_PROPIOS.write_text(json.dumps(lst, ensure_ascii=False, indent=1), encoding="utf-8")
    DETALLE_PROPIO.mkdir(parents=True, exist_ok=True)
    f = DETALLE_PROPIO / f"{slug_fecha(actual['fecha'])}.json"
    det = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    t = diff_texto(plano(antes_html), plano(despues_html))
    det[aid] = {"texto": t} if t else {}
    f.write_text(json.dumps(det, ensure_ascii=False), encoding="utf-8")
    return actual["fecha"]


def _estado_envio() -> str:
    """Fecha de la última entrada ya anunciada por correo (las anteriores no se modifican)."""
    f = RAIZ / "data" / "correo_novedades.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")).get("incluido_hasta", "") or ""
    except Exception:  # noqa: BLE001
        return ""


def cambios_premium() -> list:
    """Bitácora de la versión propia: los cambios de texto que el dueño aplicó (data/cambios_propios.json) más las
    novedades automáticas de doctrina DIAN, Consejo de Estado y CTCP (data/cambios.json, sin las listas de artículos
    del normograma). Ordenada de la más reciente a la más antigua."""
    propios = json.loads(CAMBIOS_PROPIOS.read_text(encoding="utf-8")) if CAMBIOS_PROPIOS.exists() else []
    auto = json.loads((RAIZ / "data" / "cambios.json").read_text(encoding="utf-8")) if (RAIZ / "data" / "cambios.json").exists() else []
    ids = json.loads((RAIZ / "data" / "cambios_ids.json").read_text(encoding="utf-8")) if (RAIZ / "data" / "cambios_ids.json").exists() else {}
    out = [dict(c) for c in propios if c.get("nuevos") or c.get("modificados") or c.get("eliminados")]
    for c in auto:
        x = dict(ids.get(c.get("fecha", ""), {}), **c)
        if not any(int(x.get(k) or 0) for k in ("doctrina_nuevos", "jurisprudencia_nuevas", "ctcp_nuevos")):
            continue
        out.append({k: v for k, v in x.items() if k not in ("nuevos", "modificados", "eliminados", "corte")})
    return sorted(out, key=lambda c: c.get("fecha", ""), reverse=True)


def detalle_premium() -> dict:
    """{slug de fecha: {id: detalle}} de los cambios propios (qué cambió en el texto de cada artículo)."""
    if not DETALLE_PROPIO.exists():
        return {}
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(DETALLE_PROPIO.glob("*.json"))}


# ------------------------------------------------------------------ páginas propias de leyes, decretos y resoluciones
TIPOS_NORMA = {"ley": "Ley", "decreto": "Decreto", "resolucion": "Resolución", "resolución": "Resolución", "acto-legislativo": "Acto Legislativo"}


def cargar_normas() -> list[dict]:
    """contenido/normas/<tipo>-<número>-<año>.md, p. ej. ley-2277-2022.md. Encabezado: titulo, tipo, numero, anio, fecha,
    epigrafe, enlace_oficial (opcional). El cuerpo es HTML o Markdown escrito por usted."""
    out = []
    carpeta = CONT / "normas"
    for p in sorted(carpeta.glob("*.md")) if carpeta.exists() else []:
        if p.name.startswith("_"):
            continue
        meta, cuerpo = leer_md(p)
        partes = p.stem.split("-")
        tipo = str(meta.get("tipo") or partes[0]).lower()
        numero = str(meta.get("numero") or (partes[-2] if len(partes) >= 3 else ""))
        anio = str(meta.get("anio") or (partes[-1] if len(partes) >= 3 else ""))
        nombre = f'{TIPOS_NORMA.get(tipo, tipo.capitalize())} {numero} de {anio}'.strip()
        out.append({"slug": p.stem, "tipo": TIPOS_NORMA.get(tipo, tipo.capitalize()), "numero": numero, "anio": anio, "nombre": nombre,
                    "titulo": meta.get("titulo") or nombre, "epigrafe": meta.get("epigrafe", ""), "fecha": meta.get("fecha", ""),
                    "enlace": meta.get("enlace_oficial", ""), "html": a_html(cuerpo)})
    return out
