"""Piezas visuales del sitio (diseño 2026): logo granular, encabezado, pie, presentación animada, hoja del códice,
cifras de la portada, fuentes oficiales y gráfica del recorrido histórico de la tarifa del artículo 240.

Todo se arma con los datos que recibe del constructor (construir_sitio.py); las cifras salen de los datos de cada
corrida, de modo que se actualizan solas cada vez que el flujo sincroniza el normograma, la doctrina, la jurisprudencia
o el CTCP."""
from __future__ import annotations

import html as H
import json
import re
from datetime import datetime, timedelta, timezone

E = H.escape


# ------------------------------------------------------------------ logo granular (tres barras hechas de puntos)
def _logo(clase: str = "logo") -> str:
    c = []
    for cols, filas in (((5, 9), 3), ((14.5, 18.5), 5), ((24, 28), 7)):
        for j in range(filas):
            y = 28 - j * 4
            for x in cols:
                cima = filas == 7 and j == filas - 1
                c.append(f'<circle{" class=\"cima\"" if cima else ""} cx="{x}" cy="{y}" r="1.6"/>')
    return f'<svg class="{clase}" viewBox="0 0 32 32" aria-hidden="true">{"".join(c)}</svg>'


LOGO = _logo()
# favicón: las mismas barras de puntos sobre azul noche, con la cima en oro
_fav = []
for cols, filas in (((7, 11), 3), ((15, 19), 5), ((23, 27), 7)):
    for j in range(filas):
        for x in cols:
            col = "%23C9A45C" if (filas == 7 and j == filas - 1) else "%236BBFD0"
            _fav.append(f"%3Ccircle cx='{x}' cy='{27 - j * 3.4:.1f}' r='1.5' fill='{col}'/%3E")
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
           "%3Crect width='32' height='32' rx='7' fill='%230A1526'/%3E" + "".join(_fav) + "%3C/svg%3E")

# fuentes tipográficas propias (Newsreader para títulos y texto normativo, IBM Plex Sans para la interfaz)
FUENTES = ('<link rel="preload" href="{p}assets/fonts/newsreader.woff2" as="font" type="font/woff2" crossorigin>'
           '<link rel="preload" href="{p}assets/fonts/plex-400.woff2" as="font" type="font/woff2" crossorigin>')

# tema: claro por omisión; el botón guarda la elección de cada visitante
TEMA_HEAD = ('<meta name="color-scheme" content="light dark">'
             '<script>(function(){var t;try{t=JSON.parse(localStorage.getItem("etc_tema"))}catch(e){}'
             'if(t!=="oscuro"&&t!=="claro")t="claro";'
             'document.documentElement.setAttribute("data-tema",t)})();</script>')

# ------------------------------------------------------------------ presentación animada (5 segundos)
# Se muestra con las mismas reglas de antes (INTRO_HEAD): al entrar al sitio, no al navegar por dentro.
INTRO = """<div id="intro" class="intro" role="dialog" aria-label="Presentación de Tribudata.co">
  <canvas class="intro-lienzo" aria-hidden="true"></canvas>
  <div class="intro-final">
    <p class="intro-marca">__LOGO__<span><b>Tribudata.co</b><small>Analytics and Taxes</small></span></p>
    <p class="intro-lema">Consulte el Estatuto <em>como lo hace un especialista.</em></p>
    <p class="intro-cifras">__CIFRAS__</p>
  </div>
  <button type="button" class="intro-omitir">Omitir</button>
</div>
<script>(function(){var i=document.getElementById("intro");if(!i)return;
if(document.documentElement.classList.contains("sin-intro")){i.remove();return}
var hecho=false,raf=0;function fin(){if(hecho)return;hecho=true;cancelAnimationFrame(raf);i.classList.add("intro-fin");setTimeout(function(){i.remove()},450)}
i.addEventListener("click",fin);document.addEventListener("keydown",function(e){if(e.key==="Escape")fin()});
var quieto=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches;
var cv=i.querySelector("canvas"),cx=cv.getContext&&cv.getContext("2d");
if(quieto||!cx){i.classList.add("intro-ya");setTimeout(fin,1800);return}
var W,Hh,dpr=Math.min(window.devicePixelRatio||1,1.5);function tam(){W=innerWidth;Hh=innerHeight;cv.width=Math.round(W*dpr);cv.height=Math.round(Hh*dpr);cx.setTransform(dpr,0,0,dpr,0,0)}tam();addEventListener("resize",tam);
var ET=__ETIQUETAS__,N=Math.min(520,Math.round(W*Hh/1800)),P=[],s=7;function rnd(){s=(s*16807)%2147483647;return(s-1)/2147483646}
/* cada punto deriva desde el primer cuadro (fase,amplitud): la escena nunca arranca quieta */
for(var k=0;k<N;k++)P.push({x:rnd(),y:rnd(),r:.6+rnd()*1.4,a:.2+rnd()*.55,o:rnd()<.07,f:rnd()*6.283,m:8+rnd()*22,v:.6+rnd()*.9});
var NOD=[[.5,.5,"Art. 240"],[.27,.27,"Ley 2277 de 2022"],[.74,.25,"Concepto DIAN"],[.79,.66,"CTCP"],[.24,.72,"DUR 1625"],[.52,.84,"Consejo de Estado"],[.57,.16,"Res. 227"]];
/* destino de cada punto en las barras del logo (fase 3) */
var B=[[3,18,7,11],[12.5,11,7,18],[22,3,7,26]],D=[],esc=Math.min(W,Hh)/105;
B.forEach(function(b){for(var c=0;c<4;c++)for(var f=0;f<Math.round(b[3]/2.1);f++)D.push([b[0]+(c+.5)*b[2]/4,b[1]+b[3]-(f+.5)*2.1,b[0]===22&&f>=Math.round(b[3]/2.1)-2])});
var DUR=5000,vt=0,ult=0;function ease(t){return t<.5?2*t*t:1-Math.pow(-2*t+2,2)/2}
/* los puntos se dibujan por lotes (color y opacidad) para que la animación vaya fluida aun en equipos modestos */
var LOT=[];for(var q=0;q<22;q++)LOT.push([]);var COL=["#6BBFD0","#C9A45C"];
function cuadro(now){
 /* reloj propio: si el navegador se demora en un cuadro, la animación no salta */
 var dt=ult?Math.min(now-ult,34):16;ult=now;vt+=dt;var t=vt;
 var CY=Math.min(Hh*.36,380),SP=Math.min(Hh*.62,540),Y=function(v){return CY+(v-.5)*SP};cx.clearRect(0,0,W,Hh);
 var f2=Math.max(0,Math.min(1,(t-700)/1100)),f3=Math.max(0,Math.min(1,(t-1700)/1300)),f4=Math.max(0,Math.min(1,(t-3000)/600)),e3=ease(f3),ft=t/1000;
 var ox=W/2-16*esc,oy=CY-16*esc;
 for(var q=0;q<22;q++)LOT[q].length=0;
 for(var k=0;k<P.length;k++){var p=P[k],x=p.x*W+Math.sin(ft*p.v+p.f)*p.m,y=p.y*Hh+Math.cos(ft*p.v*.8+p.f)*p.m*.7,a=p.a*(1-.55*f2),r=p.r,oro=p.o;
  if(k<D.length&&f3>0){var d=D[k];x+=(ox+d[0]*esc-x)*e3;y+=(oy+d[1]*esc-y)*e3;a+=(1-a)*e3;r+=(esc*.55-r)*e3;oro=d[2]||p.o}else if(f3>0){a*=1-f3}
  a*=1-f4;if(a<.02)continue;LOT[(oro?11:0)+Math.min(10,Math.round(a*10))].push(x,y,r)}
 for(var q=0;q<22;q++){var L=LOT[q];if(!L.length)continue;cx.globalAlpha=(q%11)/10;cx.fillStyle=COL[q<11?0:1];cx.beginPath();
  for(var m=0;m<L.length;m+=3){cx.moveTo(L[m]+L[m+2],L[m+1]);cx.arc(L[m],L[m+1],L[m+2],0,6.283)}cx.fill()}
 cx.globalAlpha=1;
 if(t<1300){cx.font="500 12px 'IBM Plex Sans',sans-serif";cx.fillStyle="rgba(107,191,208,"+(.75*Math.min(1,t/250)*(1-Math.max(0,(t-900)/400)))+")";
  for(var k=0;k<ET.length;k++){var p=P[k*11%P.length];cx.fillText(ET[k],p.x*W+Math.sin(ft*p.v+p.f)*p.m+6,p.y*Hh+Math.cos(ft*p.v*.8+p.f)*p.m*.7+4)}}
 var vis=f2*(1-f3);if(vis>0){var c0=NOD[0],e=ease(f2);cx.strokeStyle="rgba(107,191,208,"+(.55*vis)+")";cx.lineWidth=1;cx.beginPath();
  for(var k=1;k<NOD.length;k++){var n=NOD[k];cx.moveTo(c0[0]*W,Y(c0[1]));cx.lineTo((c0[0]+(n[0]-c0[0])*e)*W,Y(c0[1]+(n[1]-c0[1])*e))}cx.stroke();
  for(var k=0;k<NOD.length;k++){var n=NOD[k];cx.globalAlpha=vis;cx.fillStyle=k?"#6BBFD0":"#C9A45C";cx.beginPath();cx.arc(n[0]*W,Y(n[1]),k?4.5:7,0,6.283);cx.fill();
   cx.font=k?"500 13px 'IBM Plex Sans',sans-serif":"500 24px Newsreader,Georgia,serif";cx.fillStyle=k?"#CFE9F0":"#F2EBDD";cx.textAlign=k?"left":"center";cx.fillText(n[2],n[0]*W+(k?10:0),Y(n[1])+(k?-8:40))}
  cx.textAlign="left";cx.globalAlpha=1}
 if(t>3000)i.classList.add("intro-ya");
 if(t<DUR)raf=requestAnimationFrame(cuadro);else fin()}
/* arranca cuando la página ya pintó, para no competir con la carga inicial */
raf=requestAnimationFrame(function(){raf=requestAnimationFrame(cuadro)})})();</script>"""


def intro(cifras: str) -> str:
    etq = ["Art. 240", "Art. 689-3", "Art. 771-2", "NIC 12", "Sección 29", "Res. 227", "Ley 2277", "Art. 242",
           "DUR 1625", "NIIF 16", "Art. 107", "Ley 1314", "Art. 714", "Art. 26"]
    return (INTRO.replace("__LOGO__", _logo("logo")).replace("__CIFRAS__", E(cifras))
            .replace("__ETIQUETAS__", json.dumps(etq, ensure_ascii=False)))


# ------------------------------------------------------------------ encabezado y pie
def menu(prefijo: str, nov: dict | None) -> str:
    """Secciones del sitio; «Novedades» lleva el número de novedades de la última actualización si fue hoy."""
    n = (nov or {}).get("n", 0)
    marca = (f' data-fecha="{E(nov["fecha"][:10])}" data-n="{n}"' if nov and n else "")
    return (f'<nav class="menu-principal" aria-label="Secciones">'
            f'<a href="{prefijo}index.html#et">Estatuto Tributario</a>'
            f'<a href="{prefijo}index.html#dur">DUR 1625</a>'
            f'<a href="{prefijo}index.html#r227">Resolución 227</a>'
            f'<a href="{prefijo}mtc/index.html">Marco Técnico Contable</a>'
            f'<a class="nav-nov" href="{prefijo}novedades.html"{marca}>Novedades<i class="nov-hoy" hidden></i></a></nav>')


NOV_JS = ("<script>(function(){var a=document.querySelector('.nav-nov[data-fecha]');if(!a)return;"
          "var h=new Date(Date.now()-5*3600e3).toISOString().slice(0,10);"   # día en Bogotá (UTC-5)
          "if(a.getAttribute('data-fecha')===h){var i=a.querySelector('.nov-hoy');i.textContent=a.getAttribute('data-n')+' hoy';i.hidden=false;"
          "a.setAttribute('aria-label','Novedades: '+a.getAttribute('data-n')+' hoy')}})();"
          "document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('[data-abrir-cuenta]');if(!b)return;"
          "e.preventDefault();var C=window.ETC_CUENTA;if(!C)return;if(b.hasAttribute('data-boletin')&&C.boletin)C.boletin();else C.abrir()});</script>")


SITIO_PRINCIPAL = "https://www.tribudata.co/"
# enlace de regreso al sitio principal (misma pestaña; _top por si la página quedara dentro de un marco)
VOLVER = (f'<a class="volver-td" href="{SITIO_PRINCIPAL}" target="_top" title="Volver al sitio principal de Tribudata.co">'
          '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg>tribudata.co</a>')


ANIO = datetime.now(timezone(timedelta(hours=-5))).year     # año de Bogotá, para el © del pie


def pie(prefijo: str, corte: str, tg_url: str, cuenta: bool, extra: str = "") -> str:
    tg = f'<a href="{E(tg_url)}" target="_blank" rel="noopener">Canal de Telegram</a>' if tg_url else ""
    return f"""<footer class="pie">
  <div class="pie-in">
    <div class="pie-marca-col">
      <a class="marca marca-pie" href="{prefijo}index.html">{LOGO}<span class="marca-txt"><b>Tribudata.co</b><small class="lema">Analytics and Taxes</small></span></a>
      <p>Herramienta de consulta. No sustituye las ediciones oficiales publicadas en el Diario Oficial ni constituye asesoría tributaria.</p>
      <p class="pie-corte">Corte del normograma DIAN: {E(corte)}</p>
    </div>
    <nav class="pie-col" aria-label="Normas"><b>Normas</b><a href="{prefijo}index.html#et">Estatuto Tributario</a><a href="{prefijo}index.html#dur">DUR 1625 de 2016</a><a href="{prefijo}index.html#r227">Resolución 227 de 2025</a><a href="{prefijo}mtc/index.html">Marco Técnico Contable</a></nav>
    <nav class="pie-col" aria-label="Novedades"><b>Novedades</b><a href="{prefijo}novedades.html">Bitácora de novedades</a>{'<a href="#" data-abrir-cuenta data-boletin>Boletín por correo</a>' if cuenta else ''}{tg}</nav>
    <nav class="pie-col" aria-label="Tribudata.co"><b>Tribudata.co</b><a href="{SITIO_PRINCIPAL}" target="_top">Sitio principal · tribudata.co</a><a href="{prefijo}preliminar.html">Advertencias</a><a href="{prefijo}terminos.html">Términos de uso</a>{f'<a href="{prefijo}privacidad.html">Tratamiento de datos personales</a>' if cuenta else ''}<span>Asesoría Tributaria y Analítica de Datos</span></nav>
  </div>
  {f'<div class="pie-fuentes">{extra}</div>' if extra else ''}
  <div class="pie-legal"><p>© {ANIO} Tribudata.co. Todos los derechos reservados.</p></div>
</footer>"""


# ------------------------------------------------------------------ recorrido histórico de la tarifa general (art. 240 ET)
# Serie curada: tarifa general del impuesto de renta de personas jurídicas por año gravable.
SERIE_240 = [(1989, 30), (1996, 35), (2007, 34), (2008, 33), (2013, 25), (2017, 34), (2018, 33), (2020, 32), (2021, 31), (2022, 35)]
HITOS_240 = [(1989, "D. 624/1989", "30 %", "o"), (1995.9, "L. 223/1995", "35 %", "m"), (2006.9, "L. 1111/2006", "34→33 %", "m"),
             (2012.9, "L. 1607/2012", "25 % + CREE", "m"), (2016.9, "L. 1819/2016", "34→33 %", "m"),
             (2018.9, "L. 1943/2018 y L. 2010/2019", "33→31 %", "m"), (2022.0, "L. 2155/2021", "35 %", "m"),
             (2023.0, "L. 2277/2022", "35 %", "m"), (2025.9, "D. Leg. 1474/2025", "inexequible", "d")]


def grafica_240(w: int = 680, h: int = 300, completa: bool = True) -> str:
    """Gráfica escalonada de la tarifa general (SVG accesible). completa=False: versión pequeña para la portada."""
    if completa:
        x0, x1, y1, y0 = 34, w - 12, 150, h - 34
    else:
        x0, x1, y1, y0 = 30, w - 10, 14, h - 26
    a0, a1, v0, v1 = 1988, 2027.5, 23, 37
    X = lambda a: x0 + (a - a0) / (a1 - a0) * (x1 - x0)          # noqa: E731
    Y = lambda v: y0 - (v - v0) / (v1 - v0) * (y0 - y1)          # noqa: E731
    pts, prev = [], None
    for a, v in SERIE_240:
        if prev is not None:
            pts.append((X(a), Y(prev)))
        pts.append((X(a), Y(v)))
        prev = v
    pts.append((X(2027), Y(prev)))
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = d + f" L{X(2027):.1f},{y0} L{X(1989):.1f},{y0} Z"
    gid = "g240" + ("c" if completa else "m")
    g = [f'<svg class="graf graf-240{" graf-mini" if not completa else ""}" viewBox="0 0 {w} {h}" role="img" '
         f'aria-label="Tarifa general del impuesto de renta de personas jurídicas, 1989 a 2026: 30 % en 1989, 35 % desde 1996, 33 % desde 2008, '
         f'25 % más CREE entre 2013 y 2016, baja gradual hasta 31 % en 2021 y 35 % desde 2022.">'
         f'<defs><linearGradient id="{gid}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="var(--azul)" stop-opacity=".18"/>'
         f'<stop offset="1" stop-color="var(--azul)" stop-opacity="0"/></linearGradient></defs>']
    for v in (25, 30, 35):
        g.append(f'<line class="rej" x1="{x0}" x2="{x1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/><text x="{x0 - 6}" y="{Y(v) + 3.5:.1f}" text-anchor="end">{v}%</text>')
    anios = range(1990, 2030, 5) if completa else (1990, 2000, 2010, 2020)
    for a in anios:
        g.append(f'<text x="{X(a):.1f}" y="{h - 10}" text-anchor="middle">{a}</text>')
    if completa:
        g.append(f'<path class="cree" d="M{X(2013):.1f},{Y(34):.1f} L{X(2017):.1f},{Y(34):.1f}"/>')
    g.append(f'<path d="{area}" fill="url(#{gid})"/><path class="serie" d="{d}"/>')
    filas, FY = [-999.0] * 4, [22, 58, 94, 130]
    for a, ley, val, t in HITOS_240:
        v = [vv for aa, vv in SERIE_240 if aa <= max(a, 1989)][-1] if t != "d" else 35
        cx, cy = X(a), Y(v)
        if completa:
            ancho = max(len(ley), len(val)) * 6.3 + 10
            lx = min(max(cx, x0 + ancho / 2 - 14), x1 - ancho / 2 + 6)
            r = next((i for i in range(4) if lx - ancho / 2 > filas[i] + 6), 3)
            filas[r] = lx + ancho / 2
            ty = FY[r]
            g.append(f'<line class="guia guia-{t}" x1="{cx:.1f}" y1="{ty + 18}" x2="{cx:.1f}" y2="{cy - 6:.1f}"/>'
                     f'<text class="ley" x="{lx:.1f}" y="{ty}" text-anchor="middle">{E(ley)}</text>'
                     f'<text class="val val-{t}" x="{lx:.1f}" y="{ty + 14}" text-anchor="middle">{E(val)}</text>')
        g.append(f'<circle class="hito hito-{t}" cx="{cx:.1f}" cy="{cy:.1f}" r="{4.5 if completa else 3.4}"/>')
        if t == "d":
            g.append(f'<line class="tacha" x1="{cx - 3.5:.1f}" y1="{cy - 3.5:.1f}" x2="{cx + 3.5:.1f}" y2="{cy + 3.5:.1f}"/>')
    return "".join(g) + "</svg>"


def panel_recorrido_240() -> str:
    return ('<section class="panel-recorrido" aria-labelledby="rec-240"><div class="panel-recorrido-cab">'
            '<h2 id="rec-240">Recorrido histórico de la tarifa general</h2><span>1989 – 2026 · según las notas de vigencia del normograma DIAN</span></div>'
            f'<div class="panel-recorrido-graf">{grafica_240()}</div>'
            '<p class="leyenda"><span><i class="ley-m"></i>Reforma de la tarifa</span><span><i class="ley-d"></i>Norma declarada inexequible</span>'
            '<span><i class="ley-c"></i>Tarifa con el impuesto CREE (2013 – 2016)</span></p></section>')


# ------------------------------------------------------------------ fuentes oficiales
FUENTES_OF = [("dian", "DIAN", "Normograma y doctrina tributaria", "https://normograma.dian.gov.co/dian/compilacion/"),
              ("cc", "Corte Constitucional", "Sentencias de constitucionalidad", "https://www.corteconstitucional.gov.co/"),
              ("ce", "Consejo de Estado", "Jurisprudencia · Sección Cuarta", "https://www.consejodeestado.gov.co/"),
              ("ctcp", "Consejo Técnico de la Contaduría Pública", "Conceptos y orientaciones contables", "https://www.ctcp.gov.co/"),
              ("mincit", "Ministerio de Comercio, Industria y Turismo", "Marcos técnicos contables", "https://www.mincit.gov.co/"),
              ("imprenta", "Imprenta Nacional de Colombia", "Diario Oficial", "https://www.imprenta.gov.co/")]


# el logo de la Corte Constitucional es el escudo con el nombre al lado (en su sitio va en blanco sobre fondo oscuro)
LG_TXT = {"cc": '<span class="lg-txt" aria-hidden="true"><b>Corte Constitucional</b><small>República de Colombia</small></span>'}


def fuentes_oficiales(prefijo: str = "") -> str:
    li = "".join(f'<li><a href="{url}" target="_blank" rel="noopener" title="{E(nombre)}"><span class="lg lg-{k}">'
                 f'<img src="{prefijo}assets/fuentes/{k}.webp" alt="{E(nombre)}" loading="lazy" decoding="async">{LG_TXT.get(k, "")}</span>'
                 f'<span class="cap">{E(cap)}</span></a></li>' for k, nombre, cap, url in FUENTES_OF)
    return (f'<section class="fuentes-of portada-extra" aria-labelledby="fo-t"><p id="fo-t" class="fo-t">Concordado con las fuentes oficiales del Estado colombiano</p>'
            f'<ul>{li}</ul></section>')


def num_es(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def res227_partes(articulos: list) -> dict:
    """Artículos de la Resolución 227: compilados del texto original, adicionados después y anexos."""
    arts = [a for a in articulos if not a.get("anexo")]
    anexos = len(articulos) - len(arts)
    adic = 0
    for a in arts:
        if "." not in str(a.get("numero", "")):
            continue
        txt = json.dumps(a.get("anotaciones"), ensure_ascii=False) + " " + (a.get("texto") or "")[:600]
        if re.search(r"Art[íi]culo adicionado por", txt, re.I):
            adic += 1
    return {"articulos": len(arts), "adicionados": adic, "original": len(arts) - adic, "anexos": anexos}


# ------------------------------------------------------------------ portada
def _codice(c: dict, prefijo: str = "") -> str:
    """Hoja del códice: el artículo 240 con sus sellos, su recorrido histórico y sus concordancias reales."""
    a = c["art"]
    m = c["cuentas"]
    margen = "".join(f'<a href="{prefijo}{a["ruta"]}#{ancla}"><b>{num_es(n)}</b>{E(txt)}</a>' for n, txt, ancla in m if n)
    return f"""<article class="codice" aria-label="Ejemplo: artículo {E(a['numero'])} del Estatuto Tributario">
  <div class="cod-cab"><span>Estatuto Tributario · {E(a['ubic'])}</span><span>Texto vigente</span></div>
  <p class="cod-num"><a href="{prefijo}{a['ruta']}">Artículo {E(a['numero'])}</a></p>
  <p class="cod-epi">{E(a['epigrafe'])}</p>
  <p class="cod-txt">{E(a['inciso'])}</p>
  {a['sellos']}
  <div class="cod-rec"><span><b>Recorrido histórico</b> · tarifa general</span><span>1989 – 2026</span></div>
  {grafica_240(500, 120, False)}
  <div class="cod-margen">{margen}</div>
</article>"""


def _ventana(c: dict) -> str:
    """Vista de la aplicación: índice, texto y concordancias del artículo 240 con datos reales."""
    a = c["art"]
    arbol = "".join(f'<a class="{"on" if x[0] == a["numero"] else ""}" href="{x[2]}"><span class="n">{E(x[0])}</span>{E(x[1])}</a>' for x in c["vecinos"])
    grupos = ""
    for nombre, n, items in c["rail"]:
        if not n:
            continue
        lis = "".join(f'<li><b>{E(t)}</b>{E(d)}</li>' for t, d in items)
        grupos += f'<div class="v-grupo"><p class="v-grupo-c">{E(nombre)} <span>{num_es(n)}</span></p>{f"<ul>{lis}</ul>" if lis else ""}</div>'
    return f"""<div class="ventana" aria-hidden="true">
  <div class="v-barra"><span class="v-q">{a['numero']} tarifa personas jurídicas</span><span class="v-tabs"><span class="on">Todo</span><span>Estatuto</span><span>DUR 1625</span><span>Doctrina</span><span>Consejo de Estado</span><span>CTCP</span></span></div>
  <div class="v-indice"><p class="v-tit">Estatuto Tributario</p><p class="v-ruta">Libro I · Renta</p><p class="v-ruta v-ruta-2">{E(a['capitulo'])}</p>{arbol}</div>
  <div class="v-lectura"><p class="v-miga">Estatuto Tributario › Libro I › Tarifas</p><p class="v-num">Artículo {E(a['numero'])}</p><p class="v-epi">{E(a['epigrafe'])}</p>{a['sellos']}
    <p class="v-txt">{E(a['inciso'])}</p>
    <p class="v-desp"><b>Notas de vigencia</b> · {num_es(a['nmod'])} reformas<span>Mostrar</span></p><p class="v-desp"><b>Recorrido histórico</b> · tarifa general 1989 – 2026<span>Ver gráfica</span></p><p class="v-desp"><b>Línea de tiempo</b> · reformas y decisiones judiciales<span>Ver</span></p></div>
  <div class="v-rail"><p class="v-tit">Concordancias del artículo {E(a['numero'])}</p>{grupos}</div>
</div>"""


def portada(c: dict) -> str:
    """Cuerpo de la portada. c trae los datos de la corrida (ver construir_sitio.main)."""
    cif = c["cifras"]
    cifras = "".join(f'<li><b>{num_es(n)}</b><span>{E(t)}</span>{f"<small>{E(s)}</small>" if s else ""}</li>' for n, t, s in cif if n)
    al_dia = "".join(f'<li><a href="novedades.html#n-{E(sl)}"><time>{E(f)}</time><span class="ad-res">{E(r)}</span></a></li>' for f, r, sl in c["bitacora"][:3])
    canales = '<a class="btn btn-prim" href="novedades.html">Ver la bitácora de novedades</a>'
    if c["cuenta"]:
        canales += ('<button type="button" class="btn btn-correo" data-abrir-cuenta data-boletin><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/>'
                    '<path d="M3 7l9 6 9-6"/></svg>Recibir por correo</button>')
    if c["tg"]:
        canales += (f'<a class="btn btn-tg" href="{E(c["tg"])}" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" aria-hidden="true">'
                    '<path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z"/></svg>Canal de Telegram</a>')
    cierre_btn = '<button type="button" class="btn btn-prim" data-abrir-cuenta>Crear cuenta gratis</button>' if c["cuenta"] else ""
    return f"""<script>window.ETC_DESTACADOS={c['destacados']};</script>
<section class="heroe">
  <div class="heroe-txt">
    <p class="fecha-act"><span class="punto" aria-hidden="true"></span>Actualizado el {E(c['actualizado'])} · corte del normograma: {E(c['corte'])}</p>
    <h1>Consulte el Estatuto <em>como lo hace un especialista.</em></h1>
    <p class="bajada">El Estatuto Tributario, el Decreto Único Reglamentario 1625 de 2016 y la Resolución DIAN 227 de 2025 concordados artículo por artículo con la doctrina DIAN, las sentencias de la Sección Cuarta del Consejo de Estado y los conceptos del Consejo Técnico de la Contaduría Pública.</p>
    {c['buscador']}
  </div>
  <div class="heroe-codice portada-extra">{_codice(c)}</div>
</section>
<section id="resultados" class="resultados" hidden aria-live="polite"></section>
<section class="cifras-portada portada-extra" aria-label="El contenido en cifras"><ul class="cifras">{cifras}</ul></section>
{fuentes_oficiales()}
<section class="asi portada-extra" aria-labelledby="asi-t">
  <div class="sec-cab"><div><p class="eti">Así se consulta</p><h2 id="asi-t" class="sec-t">Índice, texto y concordancias <em>en una sola pantalla.</em></h2></div>
  <a class="btn" href="{c['art']['ruta']}">Abrir el artículo {E(c['art']['numero'])}</a></div>
  {_ventana(c)}
</section>
<section class="anatomia portada-extra" aria-labelledby="ana-t">
  <div class="ana-txt"><p class="eti">Lo que trae cada artículo</p><h2 id="ana-t" class="sec-t">Cada artículo, con todo lo que lo rodea.</h2>
  <p class="sec-b">No es un PDF del Estatuto: es la norma vigente leída como la lee un especialista, con su historia, su reglamentación y la interpretación oficial a un clic.</p></div>
  <div class="ana-grid">
    <div><p class="eti">Vigencia</p><h3>Quién lo modificó y desde cuándo</h3><p>Notas de vigencia, texto anterior, línea de tiempo de reformas y decisiones de la Corte Constitucional.</p></div>
    <div><p class="eti">Reglamentación</p><h3>El DUR 1625 que lo desarrolla</h3><p>Los artículos del decreto reglamentario y de la Resolución 227 enlazados en las dos direcciones.</p></div>
    <div><p class="eti">Doctrina</p><h3>Lo que dice la DIAN</h3><p>{num_es(c['n_doc'])} conceptos y oficios con su tesis, del más reciente al más antiguo.</p></div>
    <div><p class="eti">Jurisprudencia</p><h3>Cómo lo aplica el Consejo de Estado</h3><p>{num_es(c['n_jur'])} sentencias de la Sección Cuarta con su problema jurídico.</p></div>
  </div>
</section>
<section class="al-dia portada-extra" aria-labelledby="ad-t">
  <div class="ad-txt"><p class="eti">Al día, todos los días</p><h2 id="ad-t" class="sec-t">Sabrá qué cambió <em>antes que nadie.</em></h2>
    <div class="canales">{canales}</div></div>
  <div class="ad-lista"><ul>{al_dia or '<li><span class="ad-res">Aún no hay novedades registradas.</span></li>'}</ul>
    <a class="ad-pie" href="novedades.html">Abrir la bitácora completa <span aria-hidden="true">›</span></a></div>
</section>
<section id="indice-portada" class="indice-portada">
  <div class="sec-cab"><div><p class="eti">Índice</p><h2 class="sec-t">Recorra las normas por su estructura.</h2></div></div>
  <div class="pestanas" role="tablist">{c['pestanas']}</div>
  {c['indices']}
</section>
{c['mtc']}
<section class="cierre portada-extra"><h2 class="sec-t">Consulte gratis la norma completa.</h2>
  <div class="cierre-acc"><a class="btn" href="#indice-portada">Explorar el Estatuto</a>{cierre_btn}</div></section>
<script>(function(){{var r=document.getElementById("resultados");if(!r||!window.MutationObserver)return;
function v(){{document.body.classList.toggle("con-resultados",!r.hidden)}}v();new MutationObserver(v).observe(r,{{attributes:true,attributeFilter:["hidden"]}})}})();</script>"""
