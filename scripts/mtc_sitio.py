"""Páginas del Marco Técnico Contable (MTC) dentro del sitio del Estatuto Tributario concordado.

  mtc/index.html                 buscador del marco técnico y mapa de los marcos
  mtc/<marco>.html               normas de cada marco (Grupo 1, 2, 3, aseguramiento, otros) con su vigencia
  mtc/norma/<clave>.html         ficha de cada norma: vigencia, índice con enlaces a la compilación oficial y
                                 conceptos/orientaciones del CTCP que la interpretan, con su tesis y párrafos citados
  mtc/ley-1314.html, dur-2420.html   texto con notas de vigencia y los conceptos que citan cada artículo
  mtc/orientaciones.html         documentos de orientación técnica y pedagógica
  data/mtc/c/<año>.json          fichas de los conceptos (vista rápida)
  data/mtc/busqueda.json         índice del buscador
"""
from __future__ import annotations

import html as H
import json
import re
import shutil
from pathlib import Path

E = H.escape
RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "data" / "mtc"
ESTADOS = {"v": ("Vigente", "vigente"), "p": ("Vigencia futura o en proyecto", "aclarado"),
           "s": ("Sustituida o derogada", "derogado"), "pa": ("Vigente con transición", "modificado")}
ORDEN_MARCOS = ["g1", "g2", "g3", "ase", "otr"]
ARCH_MARCO = {"g1": "grupo-1", "g2": "grupo-2", "g3": "grupo-3", "ase": "aseguramiento", "otr": "otros-marcos"}


def num_clave(k: str):
    m = re.search(r"(\d+)$", k)
    pref = k.rsplit("-", 1)[0] if m else k
    orden = {"mc": 0, "nic": 1, "niif": 2, "ciniif": 3, "sic": 4, "pymes": 5, "micro": 6, "nicc": 7, "nia": 8, "nier": 9,
             "marco": 10, "niea": 11, "nisr": 12, "etica": 13}
    romano = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv", "xv"]
    if pref == "micro":
        return (6, romano.index(k.split("-")[1]) if k.split("-")[1] in romano else 99)
    return (orden.get(pref.split("-")[0], 20), int(m.group(1)) if m else 0, k)


def oracion(s: str) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    if s.isupper():
        s = s.lower()
        s = s[:1].upper() + s[1:]
    return s


class Sitio:
    def __init__(self, site: Path, pagina, base_url: str, meta, miles):
        self.site, self.pagina, self.base, self.meta, self.miles = site, pagina, base_url, meta, miles
        self.cat = json.loads((DATOS / "catalogo.json").read_text(encoding="utf-8"))
        self.comp = json.loads((DATOS / "indice_compilaciones.json").read_text(encoding="utf-8"))
        self.idx = json.loads((DATOS / "por_norma.json").read_text(encoding="utf-8"))
        self.fichas = {}
        for p in sorted((DATOS / "conceptos").glob("*.json")):
            self.fichas.update(json.loads(p.read_text(encoding="utf-8")))
        self.norm = {k: json.loads((DATOS / f"{k}.json").read_text(encoding="utf-8")) for k in ("l1314", "d2420")
                     if (DATOS / f"{k}.json").exists()}
        import mtc_catalogo
        self.DECRETOS, self.MARCOS = mtc_catalogo.DECRETOS, mtc_catalogo.MARCOS

    # ------------------------------------------------------------ utilidades
    def pdf(self, k: str, par: str = "") -> tuple[str, int]:
        """URL del PDF oficial (compilación del CTCP) en la página de la norma o del párrafo."""
        n = self.cat.get(k, {})
        c = self.comp.get(n.get("comp", ""), {})
        if not c:
            return "", 0
        info = c["normas"].get(k, {})
        pag = info.get("pag") or n.get("pag") or 1
        if par:
            p0 = re.split(r"–", par)[0]
            pag = info.get("par", {}).get(p0, pag)
        return f"{c['url']}#page={pag}", pag

    def lateral(self, p: str, actual: str = "") -> tuple:
        li = []
        for m in ORDEN_MARCOS:
            n = sum(1 for k, v in self.cat.items() if v["marco"] == m)
            cls = ' class="activo"' if actual == m else ""
            li.append(f'<li><a{cls} href="{p}mtc/{ARCH_MARCO[m]}.html">{E(self.MARCOS[m]["corto"])}<span class="cuenta">{n}</span></a></li>')
        ACT = ' class="activo"'
        norm = "".join(
            f'<li><a{ACT if actual == k else ""} href="{p}mtc/{v}">{E(t)}</a></li>'
            for k, v, t in (("l1314", "ley-1314.html", "Ley 1314 de 2009"), ("d2420", "dur-2420.html", "Decreto 2420 de 2015 (DUR)"),
                            ("orient", "orientaciones.html", "Orientaciones técnicas del CTCP")))
        html = (f'<p class="mtc-lat-busca"><a class="btn btn-sec" href="{p}mtc/index.html">Buscar en el marco técnico</a></p>'
                f'<h3 class="mtc-lat-t">Marcos técnicos</h3><ul class="mtc-lat">{"".join(li)}</ul>'
                f'<h3 class="mtc-lat-t">Normas marco</h3><ul class="mtc-lat">{norm}</ul>'
                f'<p class="mtc-lat-nota">Vigencias revisadas contra la normatividad vigente de MinCIT (corte: Decreto 701 de 2026). '
                f'El texto de las NIIF y las NIA se consulta en las compilaciones oficiales del CTCP.</p>')
        return ("Marco Técnico Contable", html)

    def escribir(self, ruta: str, titulo: str, desc: str, cuerpo: str, actual: str = "", lateral=None):
        p = "../" * ruta.count("/")
        extra = f'<script src="{p}assets/mtc.js" defer></script>'
        html = self.pagina(titulo, desc, cuerpo, p, self.base + ruta, "pag-mtc", extra_head=extra, doc="et", meta=self.meta,
                           lateral=lateral or self.lateral(p, actual))
        destino = self.site / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(html, encoding="utf-8")

    def chip(self, est: str) -> str:
        t, c = ESTADOS.get(est, ESTADOS["v"])
        return f'<span class="est est-{c}">{E(t)}</span>'

    def ref_concepto(self, cid: str, p: str) -> str:
        f = self.fichas.get(cid, {})
        return (f'<a class="ref" data-ref="{cid}" href="{p}index.html?ver={cid}">'
                f'<span class="badge badge-ctcp">CTCP</span> {E(f.get("r", cid))}</a>')

    def item_concepto(self, cid: str, pars, k: str, p: str) -> str:
        f = self.fichas.get(cid, {})
        enlaces = []
        for par in (pars or [])[:12]:
            url, pag = self.pdf(k, par)
            enlaces.append(f'<a href="{E(url)}" target="_blank" rel="noopener" title="Abrir el párrafo en la compilación oficial (pág. {pag})">{E(par)}</a>'
                           if url else E(par))
        otros = [x for x in f.get("n", []) if x[0] != k][:8]
        w = [x for x in f.get("w", []) if x[0] != k or self.cat.get(k, {}).get("estado") not in ("s",)]
        tesis = f.get("rs", "")
        etq = "Tesis (extracto de la respuesta)" if f.get("rx") else ("Resumen del documento" if f.get("ti") else "Tesis del CTCP")
        sin = "" if f.get("tx") or f.get("ti") else '<p class="mtc-sintexto">Texto completo en proceso de digitalización (OCR): por ahora se indexa por su tema.</p>'
        return (f'<li class="mtc-c" data-anio="{cid.split("-")[1]}">'
                f'<p class="mtc-c-cab">{self.ref_concepto(cid, p)}<span class="mtc-c-f">{E(f.get("f", ""))}</span></p>'
                f'<p class="mtc-c-tema">{E(oracion(f.get("t", "")))}</p>'
                + (f'<p class="mtc-tesis"><span>{etq}.</span> {E(tesis)}</p>' if tesis else sin)
                + (f'<p class="mtc-pars">Párrafos citados: {", ".join(enlaces)}</p>' if enlaces else "")
                + (f'<p class="mtc-otras">También cita: {" · ".join(self.enl_norma(x, p) for x in otros)}</p>' if otros else "")
                + "".join(f'<p class="mtc-aviso">Revisión frente al marco vigente: {E(x[1])} — {E(x[2])}</p>' for x in w[:3])
                + "</li>")

    @staticmethod
    def enl_norma(x, p):
        return f'<a href="{p}mtc/norma/{x[0]}.html" title="{E(x[2])}">{E(x[1])}</a>'

    @staticmethod
    def enl_ext(url, texto):
        return f'<a href="{E(url)}" target="_blank" rel="noopener">{texto}</a>'

    # ------------------------------------------------------------ páginas
    def norma(self, k: str, n: dict):
        p = "../../"
        lista = self.idx["normas"].get(k, [])
        url, pag = self.pdf(k)
        comp = self.comp.get(n.get("comp", ""), {})
        info = comp.get("normas", {}).get(k, {})
        def enl_dec(d):
            u = self.DECRETOS[d]["u"]
            a = self.enl_ext(u, E(self.DECRETOS[d]["n"])) if u.startswith("http") else f'<a href="{p}mtc/{u}">{E(self.DECRETOS[d]["n"])}</a>'
            return f'<li>{a} <span class="mtc-dec-d">{E(self.DECRETOS[d]["d"])}</span></li>'
        decs = "".join(enl_dec(d) for d in n.get("decretos", []) if d in self.DECRETOS)
        reemp = self.cat.get(n.get("reemplazo") or "", {})
        reemp_html = (f'<p class="mtc-reemp">Norma que la sustituye: <a href="{n["reemplazo"]}.html">{E(reemp["sigla"])} {E(reemp["nombre"])}</a></p>'
                      if reemp else "")
        sustituye = [(kk, v) for kk, v in self.cat.items() if v.get("reemplazo") == k]
        sust_html = (f'<p class="mtc-reemp">Sustituyó a: ' + " · ".join(f'<a href="{kk}.html">{E(v["sigla"])}</a>' for kk, v in sustituye) + "</p>"
                     if sustituye else "")
        indice = ""
        if info.get("sec"):
            filas = "".join(f'<li><a href="{E(comp["url"])}#page={s[2]}" target="_blank" rel="noopener">{E(s[0])}</a>'
                            f'<span class="mtc-par">párr. {E(s[1])} · pág. {s[2]}</span></li>' for s in info["sec"])
            indice = (f'<details class="desp mtc-indice"><summary><span class="desp-et">Índice de la norma — {len(info["sec"])} apartados '
                      f'enlazados a la compilación oficial</span></summary><div class="desp-cont"><ol class="mtc-ind">{filas}</ol>'
                      f'<p class="ayuda">Cada apartado abre el PDF oficial del CTCP en la página donde empieza. Párrafos indexados: {len(info.get("par", {}))}.</p></div></details>')
        texto = ""
        if n["marco"] == "g3" and k.startswith("micro-"):
            texto = self.texto_micro(k, p)
        boton = (f'<a class="btn" href="{E(url)}" target="_blank" rel="noopener">Texto oficial: {E(comp.get("titulo", "compilación del CTCP").split(" — ")[0])}, pág. {pag} ↗</a>'
                 if url else (f'<a class="btn" href="{E(n["url"])}" target="_blank" rel="noopener">Texto oficial ↗</a>' if n.get("url") else ""))
        items = "".join(self.item_concepto(cid, pars, k, p) for cid, pars in lista)
        anios = sorted({cid.split("-")[1] for cid, _ in lista}, reverse=True)
        filtro = (f'<div class="mtc-filtro"><input type="search" class="mtc-filtro-q" placeholder="Filtrar estos {len(lista)} documentos por tema, número o tesis…" aria-label="Filtrar conceptos">'
                  f'<select class="mtc-filtro-a" aria-label="Año"><option value="">Todos los años</option>{"".join(f"<option>{a}</option>" for a in anios)}</select></div>'
                  if len(lista) > 6 else "")
        conceptos = (f'<section class="mtc-sec" id="conceptos"><h2>Conceptos y orientaciones del CTCP <span class="cuenta">{self.miles(len(lista))}</span></h2>'
                     f'<p class="ayuda">Del más reciente al más antiguo. Clic en el concepto: vista rápida con su consulta, respuesta y normas citadas.</p>'
                     f'{filtro}<ol class="mtc-lista">{items}</ol></section>' if lista else
                     '<section class="mtc-sec" id="conceptos"><h2>Conceptos del CTCP</h2><p class="ayuda">Aún no hay conceptos del CTCP indexados que citen esta norma.</p></section>')
        marco = self.MARCOS[n["marco"]]
        nota = n.get("nota") or ("Vigente en Colombia según el texto compilado del anexo técnico correspondiente del DUR 2420 de 2015 y sus modificaciones." if n["estado"] == "v" else "")
        cuerpo = f"""<article class="articulo mtc-norma" data-id="mtc-{k}">
  <nav class="miga" aria-label="Ubicación"><a href="{p}index.html">Inicio</a> <span>›</span> <a href="{p}mtc/index.html">Marco Técnico Contable</a> <span>›</span> <a href="{p}mtc/{ARCH_MARCO[n['marco']]}.html">{E(marco['corto'])}</a></nav>
  <header class="art-cab">
    <p class="art-num"><span class="badge badge-mtc">{E(marco['corto'])}</span> {E(n['sigla'])} {self.chip(n['estado'])}</p>
    <h1>{E(n['nombre'])}</h1>
  </header>
  <section class="mtc-vig">
    <h2>Vigencia en Colombia</h2>
    <p>{E(nota)}</p>{reemp_html}{sust_html}
    {f'<details class="desp desp-vigencia"><summary><span class="desp-et">Decretos que la incorporan o modifican</span></summary><div class="desp-cont"><ol class="mtc-dec">{decs}</ol></div></details>' if decs else ''}
  </section>
  <p class="mtc-acc">{boton}<a class="btn btn-sec" href="{p}mtc/{ARCH_MARCO[n['marco']]}.html">Todas las normas del {E(marco['corto'])}</a></p>
  {indice}
  {texto}
  {conceptos}
</article>"""
        desc = f"{n['sigla']} {n['nombre']} en Colombia: vigencia, decretos, índice enlazado al texto oficial y {len(lista)} conceptos del CTCP con su tesis."
        self.escribir(f"mtc/norma/{k}.html", f"{n['sigla']} {n['nombre']} — Marco Técnico Contable | Tribudata.co", desc, cuerpo, n["marco"])

    def texto_micro(self, k: str, p: str) -> str:
        d = self.norm.get("d2420")
        if not d:
            return ""
        rom = k.split("-")[1]
        u = next((x for x in d["unidades"] if x["id"] == f"anexo-3-capitulo-{rom}"), None)
        if not u:
            return ""
        partes = [x for x in d["unidades"] if x["id"] == u["id"]]
        cuerpo = "".join(self.bloques(x["b"], p) for x in partes)
        return (f'<section class="mtc-sec mtc-texto"><h2>Texto del capítulo (Anexo 3 del DUR 2420)</h2>'
                f'<p class="ayuda">Norma colombiana de información financiera para las microempresas, con sus notas de vigencia. Fuente: compilación jurídica de Colpensiones.</p>'
                f'<div class="cuerpo-norma">{cuerpo}</div></section>')

    def bloques(self, bl: list, p: str) -> str:
        out = []
        for b in bl:
            h = self.resolver(b["h"], p)
            if b["t"] == "txt":
                out.append(f'<div class="texto-norma">{h}</div>')
            else:
                tipo = {"vigencia": "vigencia", "concordancia": "concordancias", "anterior": "anterior"}.get(b["c"], "editor")
                if "jurisprud" in b["e"].lower():
                    tipo = "jurisprudencia"
                elif "doctrina" in b["e"].lower():
                    tipo = "doctrina"
                out.append(f'<details class="desp desp-{tipo}" data-tipo="{tipo}"><summary><span class="desp-et">{E(b["e"])}</span></summary>'
                           f'<div class="desp-cont">{h}</div></details>')
        return "\n".join(out)

    def resolver(self, h: str, p: str) -> str:
        def r(m):
            doc, frag = m.group(1), H.unescape(m.group(2))
            pag = {"l1314": "ley-1314.html", "d2420": "dur-2420.html"}[doc]
            if not frag:
                return f'href="{p}mtc/{pag}"'
            ancla = "a-" + frag if re.fullmatch(r"\d+(?:\.\d+)*", frag) else re.sub(r"[^a-z0-9.]+", "-", frag.lower()).strip("-")
            return f'href="{p}mtc/{pag}#{E(ancla)}"'
        return re.sub(r'href="mtc:(\w+)/([^"]*)"', r, h)

    def marco(self, m: str):
        p = "../"
        info = self.MARCOS[m]
        normas = sorted(((k, v) for k, v in self.cat.items() if v["marco"] == m), key=lambda x: num_clave(x[0]))
        filas = []
        for k, v in normas:
            n = len(self.idx["normas"].get(k, []))
            url, pag = self.pdf(k)
            filas.append(f'<tr data-est="{v["estado"]}"><td class="mtc-sig"><a href="{p}mtc/norma/{k}.html">{E(v["sigla"])}</a></td>'
                         f'<td><a href="{p}mtc/norma/{k}.html">{E(v["nombre"])}</a>{"<br><small>" + E(v["nota"]) + "</small>" if v.get("nota") and v["estado"] != "v" else ""}</td>'
                         f'<td>{self.chip(v["estado"])}</td><td class="n">{self.miles(n) if n else "—"}</td>'
                         f'<td>{self.enl_ext(url, f"pág. {pag} ↗") if url else ""}</td></tr>')
        arts = "".join(f'<li><a href="{p}mtc/dur-2420.html#a-{a}">Artículo {a}</a> {E(self.titulo_art(a))}</li>' for a in info.get("arts", []))
        comp = [c for c in self.comp.values() if c["marco"] == m]
        comps = "".join(f'<li><a href="{E(c["url"])}" target="_blank" rel="noopener">{E(c["titulo"])} ↗</a> <span class="mtc-dec-d">{c["paginas"]} páginas · compilación al {E(c["corte"])}</span></li>' for c in comp)
        decs = sorted({d for _, v in normas for d in v.get("decretos", []) if d in self.DECRETOS}, key=lambda d: self.DECRETOS[d]["f"])
        decs_html = "".join(f'<li><b>{E(self.DECRETOS[d]["n"])}</b> <span class="mtc-dec-d">{E(self.DECRETOS[d]["d"])}</span></li>' for d in decs)
        cuerpo = f"""<article class="articulo mtc-marco">
  <nav class="miga" aria-label="Ubicación"><a href="{p}index.html">Inicio</a> <span>›</span> <a href="{p}mtc/index.html">Marco Técnico Contable</a></nav>
  <header class="art-cab"><p class="art-num"><span class="badge badge-mtc">Marco técnico</span></p><h1>{E(info['n'])}</h1></header>
  <p class="mtc-bajada">{E(info['d'])}</p>
  {f'<section class="mtc-sec"><h2>Ámbito y aplicación en el DUR 2420</h2><ul class="mtc-arts">{arts}</ul></section>' if arts else ''}
  <section class="mtc-sec"><h2>Normas del marco <span class="cuenta">{len(normas)}</span></h2>
    <div class="mtc-filtro"><input type="search" class="mtc-filtro-tabla" placeholder="Filtrar por número o nombre (ej. 16, ingresos, arrendamientos)…" aria-label="Filtrar normas"></div>
    <div class="tabla-mtc"><table class="mtc-tabla"><thead><tr><th>Norma</th><th>Nombre</th><th>Estado</th><th>Conceptos CTCP</th><th>Texto oficial</th></tr></thead><tbody>{''.join(filas)}</tbody></table></div>
  </section>
  {f'<section class="mtc-sec"><h2>Compilaciones oficiales del CTCP</h2><ul class="mtc-dec">{comps}</ul><p class="ayuda">Los textos de las normas internacionales son de la Fundación IFRS y de IFAC; aquí se enlazan, con índice por párrafos, a los PDF públicos del CTCP. Modificaciones posteriores a la compilación: ver los decretos.</p></section>' if comps else ''}
  {f'<details class="desp desp-vigencia"><summary><span class="desp-et">Decretos del marco (incorporación, modificaciones y derogatorias)</span></summary><div class="desp-cont"><ol class="mtc-dec">{decs_html}</ol></div></details>' if decs_html else ''}
</article>"""
        self.escribir(f"mtc/{ARCH_MARCO[m]}.html", f"{info['n']} — Marco Técnico Contable | Tribudata.co",
                      f"{info['n']}: normas que lo integran, vigencia en Colombia, decretos y conceptos del CTCP.", cuerpo, m)

    def titulo_art(self, num: str) -> str:
        d = self.norm.get("d2420", {"unidades": []})
        u = next((x for x in d["unidades"] if x.get("num") == num), None)
        return oracion(u["titulo"]).rstrip(".") if u else ""

    def normativa(self, clave: str):
        import mtc
        p = "../"
        d = self.norm.get(clave)
        if not d:
            return
        cfg = mtc.NORMATIVA[clave]
        idx = self.idx["d2420" if clave == "d2420" else "l1314"]
        partes, lat = [], []
        for u in d["unidades"]:
            if u["tipo"] == "pre":
                partes.append(f'<section class="mtc-pre">{self.bloques(u["b"], p)}</section>')
                continue
            if u["tipo"] == "art":
                num = u["num"]
                lista = idx.get(num, [])
                conc = ""
                if lista:
                    items = "".join(f'<li>{self.ref_concepto(c, p)} <span class="mtc-c-tema">{E(oracion(self.fichas.get(c, {}).get("t", "")))}</span></li>' for c in lista[:150])
                    conc = (f'<details class="desp desp-ctcp" data-tipo="ctcp"><summary><span class="desp-et">Conceptos del CTCP que lo citan '
                            f'<span class="cuenta">{len(lista)}</span></span></summary><div class="desp-cont"><ul class="lista-concordia">{items}</ul></div></details>')
                bl = [dict(b) for b in u["b"]]
                if bl and bl[0]["t"] == "txt":
                    bl[0]["h"] = re.sub(r'^\s*(?:<p>)?\s*(?:<b>|<strong>)*\s*<strong class="ancla">.*?</strong>\s*(?:</b>|</strong>)*', "<p>", bl[0]["h"], count=1, flags=re.S)
                der = ' <span class="etiqueta-estado derogado">Derogado</span>' if u.get("derogado") else ""
                partes.append(f'<article class="mtc-art" id="a-{E(num)}"><h3 class="mtc-art-t"><a href="#a-{E(num)}">Artículo {E(num)}.</a> {E(oracion(u["titulo"]))}{der}</h3>'
                              f'{conc}<div class="cuerpo-norma">{self.bloques(bl, p)}</div></article>')
                lat.append(f'<li class="n6"><a href="#a-{E(num)}">Art. {E(num)} {E(oracion(u["titulo"])[:60])}</a></li>')
                continue
            ancla = u["id"]
            nivel = min(u.get("nivel", 4), 4)
            if u["tipo"] == "anexo-indice":
                marco = u.get("marco")
                comp = [c for c in self.comp.values() if c["marco"] == marco]
                enl = "".join(f'<li><a href="{E(c["url"])}" target="_blank" rel="noopener">{E(c["titulo"])} ↗</a></li>' for c in comp)
                partes.append(f'<section class="mtc-anexo" id="{E(ancla)}"><h2>{E(oracion(u["titulo"]))}</h2>'
                              + (f'<p class="mtc-nota-anexo">{E(u["nota"])}</p>' if u.get("nota") else "")
                              + self.bloques(u["b"], p)
                              + f'<div class="mtc-ifrs"><p>El texto de este anexo reproduce normas internacionales (© Fundación IFRS / IFAC) y no se publica aquí. '
                              f'Consúltelo en la compilación oficial del CTCP o vea el índice por norma, con su vigencia y los conceptos que la interpretan:</p>'
                              f'<ul>{enl}<li><a href="{p}mtc/{ARCH_MARCO.get(marco, "index")}.html">Índice de normas del {E(self.MARCOS.get(marco, {}).get("corto", "marco"))}</a></li></ul></div></section>')
            else:
                partes.append(f'<section class="mtc-enc n{nivel}" id="{E(ancla)}"><h2 class="mtc-enc-t">{E(oracion(u["titulo"]))}</h2>{self.bloques(u["b"], p)}</section>')
            lat.append(f'<li class="n{nivel}"><a href="#{E(ancla)}">{E(oracion(u["titulo"])[:70])}</a></li>')
        fuente = d["meta"]["fuente"]
        cuerpo = f"""<article class="articulo mtc-normativa">
  <nav class="miga" aria-label="Ubicación"><a href="{p}index.html">Inicio</a> <span>›</span> <a href="{p}mtc/index.html">Marco Técnico Contable</a></nav>
  <header class="art-cab"><p class="art-num"><span class="badge badge-mtc">{E(cfg['corto'])}</span> Texto vigente con notas</p><h1>{E(cfg['largo'])}</h1></header>
  <p class="mtc-acc"><a class="btn btn-sec" href="{E(fuente)}" target="_blank" rel="noopener">Fuente: compilación jurídica de Colpensiones ↗</a>
  <button type="button" class="btn btn-sec" data-accion="mtc-expandir">Expandir notas</button></p>
  <div class="mtc-doc">{''.join(partes)}</div>
</article>"""
        lateral = ("Marco Técnico Contable", f'<p class="mtc-lat-busca"><a class="btn btn-sec" href="{p}mtc/index.html">Volver al buscador del marco técnico</a></p>'
                                              f'<h3 class="mtc-lat-t">{E(cfg["nombre"])}</h3><ul class="mtc-lat mtc-lat-doc">{"".join(lat)}</ul>')
        self.escribir(f"mtc/{cfg['pagina']}", f"{cfg['nombre']} concordado con los conceptos del CTCP | Tribudata.co",
                      f"{cfg['largo']}: texto vigente con notas de vigencia, concordancias y los conceptos del CTCP que citan cada artículo.",
                      cuerpo, clave, lateral=lateral)

    def orientaciones(self):
        p = "../"
        dots = sorted((f for f in self.fichas.items() if f[1].get("ti")), key=lambda x: (x[1]["ti"], int(re.sub(r"\D", "", x[1]["rad"]) or 0)))
        items = []
        for cid, f in dots:
            normas = " · ".join(f'<a href="{p}mtc/norma/{x[0]}.html">{E(x[1])}</a>' for x in f.get("n", [])[:14])
            items.append(f'<li class="mtc-c"><p class="mtc-c-cab">{self.ref_concepto(cid, p)}<span class="mtc-c-f">{E(cid.split("-")[1])}</span></p>'
                         f'<p class="mtc-c-tema">{E(f.get("t", ""))}</p>'
                         + (f'<p class="mtc-otras">Normas que desarrolla: {normas}</p>' if normas else "")
                         + f'<p class="mtc-pars"><a href="{E(f.get("u", ""))}" target="_blank" rel="noopener">Documento completo en ctcp.gov.co ↗</a></p></li>')
        cuerpo = f"""<article class="articulo mtc-marco">
  <nav class="miga" aria-label="Ubicación"><a href="{p}index.html">Inicio</a> <span>›</span> <a href="{p}mtc/index.html">Marco Técnico Contable</a></nav>
  <header class="art-cab"><p class="art-num"><span class="badge badge-mtc">CTCP</span></p><h1>Orientaciones técnicas y pedagógicas del CTCP</h1></header>
  <p class="mtc-bajada">Documentos de orientación técnica (DOT) y pedagógica (DOP) del Consejo Técnico de la Contaduría Pública, enlazados a las normas del marco técnico que desarrollan.</p>
  <ol class="mtc-lista">{''.join(items)}</ol>
</article>"""
        self.escribir("mtc/orientaciones.html", "Orientaciones técnicas del CTCP — Marco Técnico Contable | Tribudata.co",
                      "Documentos de orientación técnica y pedagógica del CTCP enlazados a las NIIF, la NIIF para las Pymes, la norma de microempresas y las NIA.",
                      cuerpo, "orient")

    def portada_mtc(self):
        p = "../"
        tarjetas = []
        for m in ORDEN_MARCOS:
            info = self.MARCOS[m]
            nn = [k for k, v in self.cat.items() if v["marco"] == m]
            nc = len({c for k in nn for c, _ in self.idx["normas"].get(k, [])})
            tarjetas.append(f'<li><a href="{p}mtc/{ARCH_MARCO[m]}.html"><b>{E(info["corto"])}</b><span>{E(info["n"].split(" — ")[-1])}</span>'
                            f'<small>{len(nn)} normas · {self.miles(nc)} conceptos</small></a></li>')
        total = len(self.fichas)
        con_normas = sum(1 for f in self.fichas.values() if f.get("n"))
        recientes = sorted((c for c in self.fichas if not self.fichas[c].get("ti")), key=lambda c: self.fichas[c].get("fi", ""), reverse=True)[:8]
        rec = "".join(f'<li>{self.ref_concepto(c, p)} <span class="mtc-c-tema">{E(oracion(self.fichas[c].get("t", "")))}</span></li>' for c in recientes)
        cuerpo = f"""<section class="heroe mtc-heroe">
  <nav class="miga" aria-label="Ubicación"><a href="{p}index.html">Inicio</a> <span>›</span> Marco Técnico Contable</nav>
  <h1>Marco Técnico Contable</h1>
  <p class="bajada">Ley 1314 de 2009, Decreto Único Reglamentario 2420 de 2015 y sus anexos — NIIF plenas, NIIF para las Pymes, norma de microempresas y normas de aseguramiento — con su vigencia en Colombia y concordados, norma por norma, con los conceptos y las orientaciones técnicas del Consejo Técnico de la Contaduría Pública.</p>
  {self.caja_busqueda(p, grande=True)}
  <ul class="cifras"><li><b>{self.miles(len(self.cat))}</b><span>normas del marco técnico</span></li><li><b>{self.miles(total)}</b><span>conceptos y orientaciones del CTCP (2014 en adelante)</span></li><li><b>{self.miles(con_normas)}</b><span>con citas norma por norma</span></li><li><b>{self.miles(sum(len(v["normas"].get(k, {}).get("par", {})) for v in self.comp.values() for k in v["normas"]))}</b><span>párrafos enlazados al texto oficial</span></li></ul>
</section>
<section class="mtc-portada-marcos"><h2>Marcos técnicos</h2><ul class="mtc-marcos">{''.join(tarjetas)}
  <li><a href="{p}mtc/ley-1314.html"><b>Ley 1314</b><span>Ley de convergencia de 2009</span><small>17 artículos con notas</small></a></li>
  <li><a href="{p}mtc/dur-2420.html"><b>DUR 2420</b><span>Decreto Único Reglamentario de 2015</span><small>articulado, anexos y notas de vigencia</small></a></li>
  <li><a href="{p}mtc/orientaciones.html"><b>Orientaciones</b><span>DOT y DOP del CTCP</span><small>{sum(1 for f in self.fichas.values() if f.get("ti"))} documentos</small></a></li></ul></section>
<section class="mtc-sec"><h2>Conceptos recientes del CTCP</h2><ul class="lista-concordia mtc-recientes">{rec}</ul></section>
<p class="mtc-nota-pie">Las NIIF, la NIIF para las Pymes y las NIA son textos de la Fundación IFRS y de IFAC incorporados en Colombia por decreto: aquí se indexan por norma, sección y párrafo, con enlace a la compilación pública del CTCP. La norma de microempresas, la Ley 1314 y el DUR 2420 se publican completos con sus notas de vigencia. Se actualiza automáticamente con los conceptos nuevos del CTCP y los cambios de la compilación jurídica.</p>"""
        self.escribir("mtc/index.html", "Marco Técnico Contable concordado: NIIF, Pymes, microempresas y NIA con conceptos del CTCP | Tribudata.co",
                      "Buscador del marco técnico contable colombiano: Ley 1314, DUR 2420, NIIF plenas, NIIF para las Pymes, microempresas y NIA, con vigencias y los conceptos del CTCP norma por norma.",
                      cuerpo)

    def caja_busqueda(self, p: str, grande=False) -> str:
        return (f'<form class="mtc-busca{" mtc-busca-grande" if grande else ""}" action="{p}mtc/index.html" method="get" role="search" autocomplete="off" data-prefijo="{p}">'
                f'<div class="caja-busqueda"><input type="search" name="q" placeholder="NIC 16 · sección 29 · microempresas · revisor fiscal · propiedad horizontal · concepto 251 de 2026…" '
                f'aria-label="Buscar en el Marco Técnico Contable" autocomplete="off"></div>'
                f'<div class="segmentos mtc-seg" role="radiogroup" aria-label="Marco">'
                f'<label><input type="radio" name="m" value="" checked> Todo</label>'
                + "".join(f'<label><input type="radio" name="m" value="{m}"> {E(self.MARCOS[m]["corto"])}</label>' for m in ORDEN_MARCOS)
                + '</div><div class="mtc-res" aria-live="polite"></div></form>')

    def seccion_portada(self) -> str:
        """Bloque del Marco Técnico Contable en la portada del sitio (después del índice del Estatuto)."""
        p = ""
        tarjetas = "".join(f'<li><a href="mtc/{ARCH_MARCO[m]}.html"><b>{E(self.MARCOS[m]["corto"])}</b><span>{E(self.MARCOS[m]["n"].split(" — ")[-1])}</span></a></li>'
                           for m in ORDEN_MARCOS)
        return f"""<section id="marco-tecnico-contable" class="mtc-portada">
  <div class="mtc-portada-cab"><p class="eti mtc-eti">Marco Técnico Contable</p><h2>Concordado norma por norma.</h2>
  <p>Ley 1314, DUR 2420 y sus anexos — NIIF plenas, Pymes, microempresas y aseguramiento — con vigencias y {self.miles(len(self.fichas))} conceptos y orientaciones del CTCP concordados norma por norma.</p></div>
  {self.caja_busqueda(p)}
  <ul class="mtc-marcos mtc-marcos-mini">{tarjetas}<li><a href="mtc/ley-1314.html"><b>Ley 1314</b><span>de 2009</span></a></li><li><a href="mtc/dur-2420.html"><b>DUR 2420</b><span>de 2015</span></a></li></ul>
</section>"""

    # ------------------------------------------------------------ datos para el navegador
    def datos(self):
        dest = self.site / "data" / "mtc"
        (dest / "c").mkdir(parents=True, exist_ok=True)
        por_anio = {}
        for cid, f in self.fichas.items():
            g = {k: v for k, v in f.items() if k not in ("fi", "m")}
            g["c"] = []        # sin citas tributarias propias (las da la ficha del Estatuto cuando existe)
            por_anio.setdefault(cid.split("-")[1], {})[cid] = g
        for a, d in por_anio.items():
            (dest / "c" / f"{a}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        # cada norma se indexa por su nombre, por los apartados de su índice (compilación oficial) y, cuando el texto es
        # colombiano y se publica completo (microempresas, Anexo 5), por su contenido
        texto_unidades = lambda pred, tope: re.sub(r"\s+", " ", " ".join(
            re.sub(r"<[^>]+>", " ", H.unescape(b["h"])) for x in self.norm.get("d2420", {"unidades": []})["unidades"] if pred(x)
            for b in x["b"] if b["t"] == "txt"))[:tope]
        normas = []
        for k, v in sorted(self.cat.items(), key=lambda x: num_clave(x[0])):
            info = self.comp.get(v.get("comp", ""), {}).get("normas", {}).get(k, {})
            apartados = list(dict.fromkeys(sec[0] for sec in info.get("sec", [])))
            cuerpo = ""
            if k.startswith("micro-"):
                cuerpo = texto_unidades(lambda x: x["id"] == f"anexo-3-capitulo-{k.split('-')[1]}", 8000)
            elif k == "liq":
                cuerpo = texto_unidades(lambda x: x.get("anexo") == "ANEXO 5", 12000)
            normas.append([k, v["sigla"], v["nombre"], v["marco"], v["estado"], len(self.idx["normas"].get(k, [])),
                           " · ".join(apartados), cuerpo + " " + v.get("nota", "")])
        arts = []
        for clave, d in self.norm.items():
            for u in d["unidades"]:
                if u["tipo"] == "art":
                    txt = re.sub(r"\s+", " ", " ".join(re.sub(r"<[^>]+>", " ", H.unescape(b["h"])) for b in u["b"] if b["t"] == "txt"))
                    arts.append([clave, u["num"], oracion(u["titulo"]).rstrip("."), txt[:2500]])
        conc = []
        for cid, f in sorted(self.fichas.items(), key=lambda x: x[1].get("fi", ""), reverse=True):
            conc.append([cid, f.get("rad", ""), oracion(f.get("t", ""))[:140], (f.get("rs") or "")[:170],
                         "".join(sorted({x for x in f.get("m", []) if x in ORDEN_MARCOS})), " ".join(x[1] for x in f.get("n", [])[:6]),
                         1 if f.get("ti") else 0, " ".join(x[0] for x in f.get("n", [])), "|".join(f.get("o", []))])
        (dest / "busqueda.json").write_text(json.dumps({"n": normas, "a": arts, "c": conc, "arch": ARCH_MARCO},
                                                       ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    def todo(self):
        self.datos()
        self.portada_mtc()
        for m in ORDEN_MARCOS:
            self.marco(m)
        for k, n in self.cat.items():
            self.norma(k, n)
        for clave in ("l1314", "d2420"):
            self.normativa(clave)
        self.orientaciones()
        return len(self.cat)
