"""
Genera el sitio estático "Estatuto Tributario concordado" de Tribudata.co a partir de:
  data/estatuto.json   (Estatuto Tributario, Decreto 624 de 1989)
  data/dur1625.json    (Decreto 1625 de 2016, Único Reglamentario en Materia Tributaria)

Salida (carpeta site/):
  index.html                    portada: buscador en vivo + índices de ambos documentos
  articulos/<n>.html            una página por artículo del ET
  dur/<n>.html                  una página por artículo del DUR 1625
  preliminar.html, disposiciones-finales.html, dur-preliminar.html, novedades.html
  assets/                       css + js
  data/                         árboles, índices de búsqueda (JSON)
  api/                          (solo con --con-api o ET_API=1) un JSON por artículo con texto, desplegables y concordancias
                                (base para IA / MCP); por defecto no se publica para no entregar la compilación en bloque

Uso: python scripts/construir_sitio.py [--base-url https://estatuto.tribudata.co/] [--salida carpeta]
"""
import argparse
import html as H
import json
import os
import re
import shutil
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
from concordar import concordar, tipos_relacion, referencias_internas  # noqa: E402
from documentos import DOCUMENTOS, doc_de_id  # noqa: E402

CAMBIOS = RAIZ / "data" / "cambios.json"
PLANTILLAS = RAIZ / "plantillas"
BASE_GRAF = "https://normograma.dian.gov.co/dian/compilacion/docs/graficas/"  # las gráficas están junto a los documentos (docs/)
BASE_DOCS = "https://normograma.dian.gov.co/dian/compilacion/docs/"
MARCA = "Tribudata.co"

ap = argparse.ArgumentParser()
ap.add_argument("--base-url", default="https://estatuto.tribudata.co/")
ap.add_argument("--salida", default=str(RAIZ / "site"))
ARGS, _ = ap.parse_known_args()
SITE = Path(ARGS.salida)
BASE_URL = ARGS.base_url.rstrip("/") + "/"
E = H.escape

DOCINFO = {k: dict(v, fin=("disposiciones-finales.html" if k == "et" else v["pre"])) for k, v in DOCUMENTOS.items()}
DOCS, ANCLAS, ARTS, REL = {}, {}, {}, {}
TIPOREL = {}        # (artículo de menor rango, artículo de mayor rango) -> reglamenta | cita | concordancia
REFS, CITADO = {}, {}   # remisiones dentro de la misma norma: id -> [ids a los que remite] / [ids que lo citan]
CONC = {}          # doctrina DIAN: id -> ficha
DOCT = {}          # id de artículo -> [ids de conceptos que lo citan]
CITA = {}          # id de concepto -> [ids de artículos citados]
JUR = {}           # jurisprudencia Consejo de Estado (Sección Cuarta): id -> ficha
MODS = {}          # id de artículo -> número de normas que lo modificaron
JURA = {}          # id de artículo -> [ids de sentencias que lo aplican]
CITAJ = {}         # id de sentencia -> [ids de artículos]
CTCP = {}          # conceptos del Consejo Técnico de la Contaduría Pública: id -> ficha
CTCPA = {}         # id de artículo -> [ids de conceptos CTCP que lo citan]
CITAT = {}         # id de concepto CTCP -> [ids de artículos citados]
# los enlaces de vista rápida (doctrina y sentencias) apuntan a una URL interna: el visor del inicio
# (index.html?ver=<id>). Así ningún entorno que intercepte enlaces externos impide la vista rápida,
# y el enlace se puede abrir en otra pestaña o compartir.
VER = "../index.html?ver="
RE_DOCS_URL = re.compile(r'href="https://normograma\.dian\.gov\.co/dian/compilacion/docs/([^"#]+)\.htm(#[^"]*)?"( target="_blank" rel="noopener")?')


def doc_de(aid: str) -> str:
    return doc_de_id(aid)


def archivo(aid: str) -> str:
    return aid[len(DOCINFO[doc_de(aid)]["prefijo"]):]


def ruta(aid: str) -> str:
    return f"{DOCINFO[doc_de(aid)]['dir']}/{archivo(aid)}.html"


def etiqueta_art(a) -> str:
    return a["numero"] if a.get("anexo") else f"Art. {a['numero']}"


# ------------------------------------------------------------------ texto
SIGLAS = {"IVA", "ICR", "DIAN", "CHC", "GMF", "ECE", "UVT", "ZESE", "ZOMAC", "IPC", "TRM", "NIT", "RUT", "CDT",
          "ESAL", "ICA", "INC", "CERT", "PYME", "PYMES", "ONG", "ZF", "SAS", "S.A.", "S.A.S.", "TIC", "ACPM",
          "CIF", "FOB", "CTI", "CREE", "FINDETER", "ICETEX", "SENA", "ICBF", "FONADE", "IFRS", "NIIF", "OCDE", "CBDT",
          "RST", "SIMPLE.", "CNV", "PIB", "TES", "SECOP", "MUISCA", "RUB", "SAGRILAFT", "CRS", "FATCA", "NIIF.", "COP"}
ROMANOS = re.compile(r"^[IVXLC]+[.,;:)]?$")


def oracion(t: str) -> str:
    """Convierte títulos en MAYÚSCULAS a tipo oración, respetando siglas, romanos y notas <...>."""
    if not t:
        return t
    out = []
    for parte in re.split(r"(<[^>]*>)", t):
        if parte.startswith("<"):
            interior = parte[1:-1]
            out.append("<" + oracion(interior) + ">" if len(interior.split()) > 3 else parte)
            continue
        letras = [c for c in parte if c.isalpha()]
        if not parte.strip() or not letras or sum(c.isupper() for c in letras) / len(letras) < 0.7:
            out.append(parte)
            continue
        nuevos = []
        for tk in re.split(r"(\s+)", parte):
            base = tk.strip("().,;:\"'")
            if base.upper() in SIGLAS or ROMANOS.match(tk) or (tk.startswith("(") and len(base) <= 6 and base.isupper()):
                nuevos.append(tk)
            else:
                nuevos.append(tk.lower())
        out.append("".join(nuevos))
    r = "".join(out)
    r = re.sub(r"(^|[.:]\s+)([a-záéíóúñü])", lambda m: m.group(1) + m.group(2).upper(), r)
    r = re.sub(r"^(\s*<[^>]*>\s*)([a-záéíóúñü])", lambda m: m.group(1) + m.group(2).upper(), r)
    for a, b in (("Titulo", "Título"), ("Capitulo", "Capítulo"), ("Articulo", "Artículo"), ("Seccion", "Sección")):
        r = re.sub(rf"\b{a}\b", b, r)
    return r


def sin_notas(t: str) -> str:
    t = re.sub(r"\s*<[^>]*>\s*", " ", t)
    return re.sub(r"\s*<[^>]*$", "", t).strip()


def titulo_bonito(t: str) -> str:
    return re.sub(r"&lt;(.*?)&gt;", r'<span class="nota-ed">&lt;\1&gt;</span>', E(t))


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


# ------------------------------------------------------------------ enlaces
def resolver(fr: str, prefijo: str, graf: set, doc_actual: str) -> str:
    def h(m):
        destino, ancla = m.group(1), H.unescape(m.group(2))
        v = ANCLAS.get(destino, {}).get(ancla)
        if v and v.startswith("art/"):
            aid = v[4:]
            return f'href="{prefijo}{ruta(aid)}" class="ref" data-ref="{aid}"'
        if v and v.startswith("sec/"):
            return f'href="{prefijo}index.html#{v[4:]}"'
        return f'href="{BASE_DOCS}{DOCINFO[destino]["archivo"]}.htm#{E(ancla)}" target="_blank" rel="noopener"'

    fr = re.sub(r'href="et:x/([a-z0-9]+)/([^"]+)"', h, fr)
    fr = re.sub(r'href="et:nota/([^"]+)"', lambda m: f'href="{prefijo}{DOCINFO[doc_actual]["fin"]}#{m.group(1)}"', fr)

    def s(m):
        nombre = m.group(1)
        if nombre in graf:
            return f'src="{prefijo}graficas/{nombre}" loading="lazy"'
        return f'src="{BASE_GRAF}{nombre}" loading="lazy"'

    fr = re.sub(r"""src=["']et:img/([^"']+)["']""", s, fr)
    fr = re.sub(r'<a class="bookmarkaj" name="(NP\d+)">', r'<a class="bookmarkaj" id="\1" name="\1">', fr)
    # enlaces a conceptos/oficios DIAN del catálogo: vista rápida
    if CONC:
        def c(m):
            cid = "c-" + m.group(1)
            if cid in CONC:
                return f'href="{VER}{cid}" class="ref" data-ref="{cid}" data-externo="{m.group(1)}"'
            return m.group(0)
        fr = RE_DOCS_URL.sub(c, fr)
    # enlaces en texto plano (p. ej. PDF de anexos publicados en el Diario Oficial)
    fr = re.sub(r'(?<=[\s>:])(https?://(?:[^<"\n]+?\.pdf\b|[^\s<"]+))',
                lambda m: f'<a href="{m.group(1).replace(" ", "%20")}" target="_blank" rel="noopener">{m.group(1)}</a>', fr)
    return fr


# ------------------------------------------------------------------ plantilla
import diseno  # noqa: E402  (piezas visuales del diseño 2026)
FUENTES = diseno.FUENTES
LOGO = diseno.LOGO
FAVICON = diseno.FAVICON
# la presentación se muestra al entrar desde fuera del sitio; no al volver al inicio desde un artículo ni al llegar con ?q=
# La presentación solo sale al entrar al sitio (pestaña nueva, desde otro sitio o un enlace externo) o al recargar;
# nunca al navegar dentro del sitio, al volver con «Atrás» ni al abrir un enlace con búsqueda (?q=) o vista (?ver=).
INTRO_HEAD = ("<script>(function(){var d=document.documentElement,interno=false,tipo='navigate',visto=false,ss=null;"
              "try{interno=!!document.referrer&&new URL(document.referrer).origin===location.origin}catch(e){}"
              "try{var n=performance.getEntriesByType('navigation')[0];if(n)tipo=n.type}catch(e){}"
              "try{ss=sessionStorage;visto=ss.getItem('etc_intro')==='1'}catch(e){}"
              "var ver=!/[?&](q|ver)=/.test(location.search)&&(tipo==='reload'||(tipo==='navigate'&&!interno)||(!visto&&tipo!=='back_forward'&&!interno));"
              "try{ss&&ss.setItem('etc_intro','1')}catch(e){}"
              "d.className+=ver?' con-intro':' sin-intro'})();</script>")
# tema claro/oscuro: se fija antes de pintar (sin parpadeo); por omisión sigue la preferencia del sistema
TEMA_HEAD = diseno.TEMA_HEAD
INTRO = ""            # se arma en main() con las cifras de la corrida
NOV = {}              # última actualización de la bitácora (fecha y número de novedades) para el menú
BTN_TEMA = ('<button type="button" class="btn-tema" aria-label="Cambiar entre modo claro y oscuro" title="Modo claro / oscuro">'
            '<svg class="i-luna" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7z"/></svg>'
            '<svg class="i-sol" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/></svg>'
            '</button>')
CASA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 11.5 12 4l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>'


DOCS_JS = json.dumps(dict({k: {"prefijo": v["prefijo"], "dir": v["dir"], "corto": v["corto"], "nombre": v["nombre"]}
                           for k, v in DOCINFO.items()},
                          doc={"prefijo": "c-", "dir": "", "corto": "Doctrina DIAN", "nombre": "Doctrina DIAN (conceptos y oficios)",
                               "externo": BASE_DOCS},
                          jur={"prefijo": "s-", "dir": "", "corto": "Consejo de Estado",
                               "nombre": "Jurisprudencia del Consejo de Estado, Sección Cuarta"},
                          ctcp={"prefijo": "t-", "dir": "", "corto": "CTCP",
                                "nombre": "Conceptos del Consejo Técnico de la Contaduría Pública"}), ensure_ascii=False, separators=(",", ":"))


def _cuenta_cfg() -> dict:
    """Configuración del registro gratuito (data/cuenta.json); sin URL ni clave de Supabase queda apagado."""
    ruta = RAIZ / "data" / "cuenta.json"
    cfg = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    cfg = {k: v for k, v in cfg.items() if not k.startswith("_")}
    for k in ("supabase_url", "supabase_clave_publica"):     # también se pueden pasar como secretos del flujo
        cfg[k] = os.environ.get("ET_" + k.upper(), cfg.get(k, "")) or ""
    if os.environ.get("ET_REGISTRO_DEMO") == "1":
        cfg["demo"] = True
    clave = cfg.get("supabase_clave_publica") or ""
    secreta = clave.startswith("sb_secret_")
    if clave.count(".") == 2:                                  # clave antigua en formato JWT: revisar el rol
        import base64
        try:
            carga = clave.split(".")[1]
            secreta = secreta or '"service_role"' in base64.urlsafe_b64decode(carga + "=" * (-len(carga) % 4)).decode("utf-8", "ignore")
        except Exception:  # noqa: BLE001
            pass
    if secreta:
        raise SystemExit("data/cuenta.json: esa es la clave SECRETA de Supabase; use la clave pública (anon / publishable).")
    return cfg


BAJA_JS = r"""(function(){
  var m=document.getElementById("m"),b=document.getElementById("b"),CFG=window.ETC_CUENTA_CFG||{};
  var t=new URLSearchParams(location.search).get("t")||"";
  if(!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(t)){
    m.textContent="Este enlace no es válido. Usa el enlace «Dejar de recibir estos correos» que aparece al final de cada correo de novedades.";b.hidden=true;return}
  b.addEventListener("click",function(){
    b.disabled=true;m.textContent="Procesando…";
    if(CFG.demo){m.textContent="Listo: ya no recibirás el resumen de novedades (modo de prueba).";b.hidden=true;return}
    fetch(String(CFG.supabase_url).replace(/\/$/,"")+"/rest/v1/rpc/baja_novedades",{method:"POST",
      headers:{"apikey":CFG.supabase_clave_publica,"Content-Type":"application/json"},body:JSON.stringify({t:t})})
    .then(function(r){if(!r.ok)throw new Error(r.status);return r.json()})
    .then(function(ok){b.hidden=true;m.textContent=ok?"Listo: ya no recibirás el resumen de novedades. Tu cuenta sigue activa y el Estatuto sigue siendo gratuito.":"No encontramos una suscripción con este enlace; es posible que ya te hayas dado de baja."})
    .catch(function(){b.disabled=false;m.textContent="No se pudo completar ahora. Inténtalo de nuevo en unos minutos."});
  });
})();"""


ACCESO_JS = r"""(function(){
  var m=document.getElementById("m"),CFG=window.ETC_CUENTA_CFG||{};
  var h=new URLSearchParams(location.hash.slice(1)),q=new URLSearchParams(location.search);
  var err=h.get("error_description")||q.get("error_description"),at=h.get("access_token"),rt=h.get("refresh_token");
  var volver=function(){var v=null;try{v=sessionStorage.getItem("etc_volver");sessionStorage.removeItem("etc_volver")}catch(e){}
    location.replace(v&&v.indexOf(location.origin+"/")===0?v:"index.html")};
  if(err){m.textContent="No se pudo completar el ingreso: "+err;return}
  if(!at||!rt){m.textContent="El enlace de ingreso está incompleto o venció. Vuelve a intentarlo desde el Estatuto.";return}
  history.replaceState(null,"",location.pathname+location.search);
  if(q.get("ventana")==="1"&&window.opener&&!window.opener.closed){
    try{window.opener.postMessage({tipo:"etc-sesion",access_token:at,refresh_token:rt},location.origin);
      m.textContent="Listo. Ya puedes cerrar esta ventana.";setTimeout(function(){window.close()},400);return}catch(e){}
  }
  var s=document.createElement("script");s.src="assets/supabase.js";
  s.onload=function(){
    var c=window.supabase.createClient(CFG.supabase_url,CFG.supabase_clave_publica,{auth:{flowType:"implicit",persistSession:true,autoRefreshToken:true,detectSessionInUrl:false,storageKey:"etc-sesion"}});
    c.auth.setSession({access_token:at,refresh_token:rt}).then(function(r){if(r.error){m.textContent="No se pudo completar el ingreso: "+r.error.message;return}volver()});
  };
  s.onerror=function(){m.textContent="No se pudo cargar el servicio de registro."};
  document.head.appendChild(s);
})();"""


def politica_secciones(c):
    """Secciones de la política de tratamiento de datos: lista de (ancla, título, html). Datos del responsable desde data/cuenta.json."""
    resp = E(c.get("responsable") or MARCA)
    ident = E(c.get("responsable_identificacion") or "")
    domicilio = E(c.get("domicilio") or "Colombia")
    direccion = E(c.get("direccion") or "")
    telefono = E(c.get("telefono") or "")
    contacto = c.get("contacto") or ""
    if not contacto:
        print("AVISO: data/cuenta.json no tiene correo de contacto; la política de datos lo mostrará como pendiente.")
    correo = f'<a href="mailto:{E(contacto)}">{E(contacto)}</a>' if contacto else "<b>[correo de contacto pendiente]</b>"
    vig = E(c.get("fecha_vigencia") or c.get("version_politica") or "")
    cel = ("número de celular" if c.get("celular_obligatorio") else "número de celular, si usted decide suministrarlo")
    ficha = [f"<li><b>Responsable:</b> {resp}{', ' + ident if ident else ''}</li>",
             f"<li><b>Domicilio:</b> {domicilio}</li>"]
    if direccion:
        ficha.append(f"<li><b>Dirección:</b> {direccion}</li>")
    ficha.append(f"<li><b>Correo para consultas y reclamos:</b> {correo}</li>")
    if telefono:
        num = re.sub(r"\D", "", c.get("telefono") or "")
        if len(num) == 10:
            num = "57" + num
        enlace = (f"https://wa.me/{num}" if "whatsapp" in telefono.lower() else f"tel:+{num}")
        nueva = ' target="_blank" rel="noopener"' if enlace.startswith("https") else ""
        ficha.append(f'<li><b>Teléfono:</b> <a href="{enlace}"{nueva}>{telefono}</a></li>')
    ficha.append(f'<li><b>Sitio:</b> <a href="{E(BASE_URL)}">{E(BASE_URL.split("//")[-1].rstrip("/"))}</a>, también incrustado en tribudata.co</li>')
    S = []
    S.append(("responsable", "Responsable del tratamiento", f"""
<p>{resp} es el responsable del tratamiento de los datos personales que se recogen en el Estatuto Tributario de {MARCA}, la herramienta
gratuita de consulta del Estatuto Tributario, el Decreto 1625 de 2016, la Resolución DIAN 227 de 2025 y sus concordancias.</p>
<ul class="ficha-resp">{''.join(ficha)}</ul>
<p>Las consultas y los reclamos sobre datos personales los atiende directamente {resp} por medio del correo indicado, que es el canal oficial
para ejercer los derechos descritos en esta política.</p>"""))
    S.append(("marco", "Marco legal y principios", """
<p>Esta política se expide en cumplimiento del artículo 15 de la Constitución Política (derecho de <i>habeas data</i>), la Ley Estatutaria 1581 de 2012
y el Decreto 1074 de 2015 (Parte 2, Título 2, Capítulo 25, que compiló el Decreto 1377 de 2013), y de las demás normas que los modifiquen o complementen.</p>
<p>El tratamiento se rige por los principios del artículo 4 de la Ley 1581 de 2012: legalidad, finalidad, libertad, veracidad o calidad, transparencia,
acceso y circulación restringida, seguridad y confidencialidad.</p>"""))
    S.append(("definiciones", "Definiciones", """
<dl class="definiciones">
<dt>Titular</dt><dd>La persona natural cuyos datos personales son objeto de tratamiento: en este caso, quien se registra en la herramienta.</dd>
<dt>Dato personal</dt><dd>Cualquier información vinculada o que pueda asociarse a una persona natural determinada o determinable.</dd>
<dt>Tratamiento</dt><dd>Cualquier operación sobre datos personales, como la recolección, el almacenamiento, el uso, la circulación o la supresión.</dd>
<dt>Responsable</dt><dd>Quien decide sobre la base de datos y el tratamiento de los datos.</dd>
<dt>Encargado</dt><dd>Quien trata datos personales por cuenta del responsable, como los proveedores tecnológicos que alojan la información.</dd>
<dt>Autorización</dt><dd>El consentimiento previo, expreso e informado del titular para el tratamiento de sus datos.</dd>
</dl>"""))
    S.append(("datos", "Datos que recogemos", f"""
<p>Al registrarse, el titular entrega directamente:</p>
<ul>
<li>Correo electrónico, que identifica la cuenta y sirve para enviar el código de acceso.</li>
<li>Nombre completo y profesión o perfil (por ejemplo, contador público, abogado, estudiante o funcionario público).</li>
<li>{cel[0].upper() + cel[1:]}.</li>
<li>La constancia de su autorización: fecha, versión de esta política y si aceptó o no recibir comunicaciones comerciales.</li>
</ul>
<p>Si ingresa con Google, Google nos entrega su correo y su nombre, y puede incluir la imagen de su perfil; la imagen no se usa ni se muestra.</p>
<p>Por seguridad, los servicios de autenticación y de alojamiento del sitio registran datos técnicos del acceso: fecha y hora de registro y de
cada ingreso, dirección IP y tipo de navegador o dispositivo.</p>
<p>En su propio navegador, y no en nuestros servidores, la herramienta guarda el tiempo de uso, los avisos de registro mostrados, la sesión
abierta y sus preferencias de visualización (por ejemplo, el modo claro u oscuro). El sitio no usa cookies publicitarias ni herramientas de
analítica de terceros.</p>
<p>Las búsquedas que hace y los artículos, conceptos o sentencias que consulta no se asocian a su cuenta ni se guardan en nuestra base de datos.
No pedimos datos sensibles (artículo 5 de la Ley 1581 de 2012) ni datos de niños, niñas o adolescentes.</p>"""))
    S.append(("finalidades", "Finalidades del tratamiento", """
<ul>
<li>Crear y administrar la cuenta gratuita y autenticar su acceso a la herramienta.</li>
<li>Proteger el servicio: prevenir el uso abusivo o automatizado, controlar el tiempo de uso sin registro y mantener la seguridad.</li>
<li>Administrar el plan asociado a la cuenta (gratuito o, cuando exista, premium).</li>
<li>Enviar comunicaciones sobre el servicio: códigos de acceso, cambios en la herramienta o en sus condiciones y avisos de seguridad.</li>
<li>Elaborar estadísticas agregadas y anónimas sobre los perfiles de usuarios, para mejorar los contenidos.</li>
<li>Atender consultas, reclamos y requerimientos de autoridades, y cumplir las obligaciones legales.</li>
<li>Solo si el titular lo autoriza aparte, con la casilla opcional: enviarle novedades normativas, contenidos y ofertas de Tribudata.co,
incluidas las de planes premium, y el resumen por correo de cada actualización de la herramienta (como máximo uno al día).
Puede retirar esta autorización en cualquier momento, con el enlace que trae cada correo, sin afectar su cuenta.</li>
</ul>
<p>Los datos no se usan para finalidades distintas de las aquí descritas sin una nueva autorización del titular.</p>"""))
    S.append(("autorizacion", "Autorización del titular", f"""
<p>La autorización se otorga en dos momentos del registro. En la ventana de ingreso se informa que, al continuar, el titular acepta esta política.
Luego, en el formulario de perfil, el titular marca la casilla obligatoria de autorización del tratamiento antes de guardar sus datos; la casilla
de comunicaciones comerciales es independiente y opcional.</p>
<p>{resp} conserva la prueba de la autorización (fecha y versión de la política) y puede entregarla al titular cuando la solicite.
El titular puede revocar la autorización en cualquier momento, salvo cuando exista un deber legal o contractual de conservar los datos.</p>"""))
    S.append(("encargados", "Encargados y transmisión internacional", f"""
<p>Para operar la herramienta, {resp} se apoya en proveedores tecnológicos que actúan como encargados y tratan los datos solo por su cuenta,
para las finalidades de esta política y con medidas de seguridad:</p>
<ul>
<li><b>Supabase</b>: autenticación de usuarios y base de datos de perfiles.</li>
<li><b>Proveedor de correo electrónico</b>: envío de los códigos de acceso y, a quienes lo autorizaron, del resumen de novedades.</li>
<li><b>GitHub Pages</b>: alojamiento del sitio web.</li>
</ul>
<p>Si el titular elige ingresar con su cuenta de Google, Google verifica su identidad conforme a su propia política de privacidad.</p>
<p>Algunos de estos proveedores tienen servidores fuera de Colombia, por lo que los datos pueden ser objeto de transmisión internacional.
Al aceptar esta política el titular autoriza esa transmisión, que se hace solo para prestar el servicio. {resp} no vende, alquila ni cede
los datos personales a terceros.</p>"""))
    S.append(("derechos", "Derechos del titular", f"""
<p>De acuerdo con el artículo 8 de la Ley 1581 de 2012, el titular tiene derecho a:</p>
<ul>
<li>Conocer, actualizar y rectificar sus datos personales.</li>
<li>Solicitar prueba de la autorización otorgada.</li>
<li>Ser informado, previa solicitud, del uso que se ha dado a sus datos.</li>
<li>Presentar quejas ante la Superintendencia de Industria y Comercio por infracciones al régimen de protección de datos.</li>
<li>Revocar la autorización o pedir la supresión de sus datos cuando no se respeten los principios, derechos y garantías legales,
siempre que no exista un deber legal o contractual de conservarlos.</li>
<li>Acceder en forma gratuita a sus datos personales.</li>
</ul>
<p>Estos derechos los puede ejercer el titular, sus causahabientes, su representante o apoderado, o quien actúe por estipulación a favor de otro.</p>"""))
    S.append(("consultas", "Consultas", f"""
<p>Para consultar sus datos o el uso que se les ha dado, el titular escribe a {correo} desde el correo con el que se registró, o acreditando
su identidad, e indica qué información solicita.</p>
<p>La consulta se responde en un término máximo de diez (10) días hábiles contados desde el día siguiente a su recibo. Si no es posible
atenderla en ese plazo, se informarán los motivos y la fecha de respuesta, que no superará cinco (5) días hábiles más (artículo 14 de la Ley 1581 de 2012).</p>"""))
    S.append(("reclamos", "Reclamos", f"""
<p>Si el titular considera que sus datos deben corregirse, actualizarse o suprimirse, o advierte un incumplimiento de la ley, puede presentar
un reclamo a {correo} con:</p>
<ul>
<li>Su identificación y el correo con el que se registró.</li>
<li>La descripción de los hechos que dan lugar al reclamo y lo que solicita.</li>
<li>La dirección o el correo donde recibirá la respuesta, y los documentos que quiera hacer valer.</li>
</ul>
<p>Si el reclamo está incompleto, dentro de los cinco (5) días hábiles siguientes se le pedirá completarlo; si pasan dos (2) meses sin
que lo haga, se entenderá que desistió. Una vez recibido el reclamo completo, en no más de dos (2) días hábiles se marcará el registro con la
leyenda "reclamo en trámite".</p>
<p>El reclamo se resuelve en un término máximo de quince (15) días hábiles contados desde el día siguiente a su recibo. Si no es posible
en ese plazo, se informarán los motivos y la fecha de respuesta, que no superará ocho (8) días hábiles más (artículo 15 de la Ley 1581 de 2012).</p>
<p>Antes de acudir a la Superintendencia de Industria y Comercio, el titular debe agotar este trámite de consulta o reclamo ante {resp}
(artículo 16 de la Ley 1581 de 2012).</p>"""))
    S.append(("seguridad", "Seguridad de la información", """
<ul>
<li>El acceso no usa contraseñas: se hace con Google o con un código de un solo uso, de seis dígitos, enviado al correo del titular.</li>
<li>Toda la comunicación viaja cifrada (HTTPS).</li>
<li>La base de datos aplica seguridad por filas: cada usuario solo puede leer y modificar su propio perfil, y nadie puede cambiar su plan
desde el navegador.</li>
<li>Las claves de administración de la base de datos no se publican en el sitio y solo las conoce el responsable.</li>
</ul>
<p>Ningún sistema es infalible; si ocurre un incidente que comprometa datos personales, se informará a los titulares afectados y a la
Superintendencia de Industria y Comercio en los términos de ley.</p>"""))
    S.append(("menores", "Niños, niñas y adolescentes", f"""
<p>La herramienta está dirigida a personas mayores de edad. {resp} no recoge a sabiendas datos de menores de 18 años; si detecta un registro
de un menor, lo suprimirá.</p>"""))
    S.append(("conservacion", "Conservación y supresión", f"""
<p>Los datos de la cuenta se conservan mientras ella exista. Cuando el titular solicita la supresión de su cuenta o revoca la autorización,
los datos se eliminan dentro de los términos previstos para los reclamos, salvo que exista un deber legal o contractual de conservarlos.</p>
<p>Los datos técnicos de acceso permanecen en los registros de los proveedores durante los plazos que estos fijan para la seguridad de sus servicios.
Los datos guardados en el navegador del titular se eliminan al cerrar sesión o al borrar los datos del sitio en el navegador.</p>"""))
    S.append(("naturaleza", "Naturaleza del servicio", f"""
<p>El Estatuto Tributario de {MARCA} es una herramienta de consulta. Sus textos, concordancias y enlaces a doctrina y jurisprudencia tienen
carácter informativo: no sustituyen las ediciones oficiales publicadas en el Diario Oficial ni constituyen asesoría tributaria, contable o
jurídica. Vea la <a href="preliminar.html">advertencia</a> de la herramienta.</p>"""))
    S.append(("rnbd", "Registro Nacional de Bases de Datos", f"""
<p>{resp} inscribirá esta base de datos en el Registro Nacional de Bases de Datos de la Superintendencia de Industria y Comercio cuando la ley
le imponga esa obligación, y la mantendrá actualizada.</p>"""))
    S.append(("cambios", "Cambios a esta política", """
<p>Esta política puede actualizarse por cambios normativos o del servicio. La versión vigente siempre estará publicada en esta página, con su
fecha. Si un cambio afecta las finalidades del tratamiento, se pedirá al titular una nueva autorización la próxima vez que ingrese.</p>"""))
    S.append(("vigencia", "Vigencia", f"""
<p>Esta política rige desde el {vig}. La base de datos de usuarios registrados estará vigente mientras se preste el servicio del Estatuto
Tributario de {MARCA} y, después, durante el tiempo necesario para cumplir las obligaciones legales.</p>"""))
    return S


POLITICA_JS = r"""(function(){var B=document.body,bm=document.querySelector(".btn-menu"),P=[];
document.querySelectorAll(".indice-doc a").forEach(function(a){var s=document.getElementById(a.getAttribute("href").slice(1));if(s)P.push([s,a]);
a.addEventListener("click",function(){if(window.innerWidth<=980){B.classList.remove("menu-abierto");if(bm)bm.setAttribute("aria-expanded","false");}});});
function marcar(){var y=window.innerHeight*.3,act=P[0],fin=window.innerHeight+window.scrollY>=document.documentElement.scrollHeight-4;
P.forEach(function(p){if(p[0].getBoundingClientRect().top<=y)act=p;});if(fin)act=P[P.length-1];
P.forEach(function(p){var on=p===act;p[1].classList.toggle("actual",on);if(on)p[1].setAttribute("aria-current","location");else p[1].removeAttribute("aria-current");});}
if(P.length){window.addEventListener("scroll",marcar,{passive:true});window.addEventListener("resize",marcar);marcar();}})();"""



TERMINOS_VERSION = "1.0 del 5 de diciembre de 2026"


def terminos_secciones() -> list:
    """Secciones de los términos de uso: lista de (ancla, título, html)."""
    c = CUENTA or {}
    contacto = c.get("contacto") or ""
    correo = f'<a href="mailto:{E(contacto)}">{E(contacto)}</a>' if contacto else "los canales de contacto de Tribudata.co"
    fuentes = " · ".join(f'<a href="{BASE_DOCS}{v["archivo"]}.htm" target="_blank" rel="noopener">{E(v["nombre"])}</a>' for v in DOCINFO.values())
    return [
        ("objeto", "Qué es este servicio",
         f"<p>El Estatuto Tributario concordado de {MARCA} es una herramienta de consulta gratuita. Reúne el Estatuto Tributario, el "
         "Decreto Único Reglamentario 1625 de 2016, la Resolución DIAN 227 de 2025 y el Marco Técnico Contable, concordados con la doctrina "
         "de la DIAN, la jurisprudencia del Consejo de Estado y los conceptos del Consejo Técnico de la Contaduría Pública.</p>"
         "<p>No sustituye las ediciones oficiales publicadas en el Diario Oficial ni constituye asesoría tributaria, contable o jurídica. "
         "Antes de tomar una decisión, verifique el texto en la fuente oficial.</p>"),
        ("derechos", "Derechos de autor",
         "<p>Los textos de las normas y de las decisiones judiciales son de libre reproducción, conforme al artículo 41 de la Ley 23 de 1982, "
         "con la obligación de ajustarse a la edición oficial.</p>"
         f"<p>Son de {MARCA} y están protegidos por la Ley 23 de 1982 y la Decisión Andina 351 de 1993: la selección y organización "
         "de la compilación, las concordancias, índices, fichas, cifras, líneas de tiempo y resúmenes elaborados para el sitio, su diseño, "
         f"su código fuente y la marca {MARCA}. <b>Todos los derechos reservados.</b></p>"
         "<p>Las notas de vigencia y las concordancias tomadas del normograma oficial pertenecen a sus editores y se muestran con mención de la fuente.</p>"),
        ("permitido", "Qué puede hacer",
         "<ul><li>Consultar el contenido para su trabajo, su estudio o su ejercicio profesional.</li>"
         f"<li>Citar artículos, notas o fichas en sus documentos, con mención de {MARCA} y enlace a la página consultada.</li>"
         "<li>Compartir los enlaces de las páginas.</li></ul>"),
        ("prohibido", "Qué requiere autorización escrita",
         "<ul><li>Copiar, descargar o extraer la compilación de forma masiva o automatizada (robots, <i>scraping</i> o programas similares).</li>"
         "<li>Republicar el contenido en otro sitio, aplicación, base de datos o servicio, gratuito o de pago.</li>"
         "<li>Usar el contenido para entrenar o alimentar sistemas de inteligencia artificial.</li>"
         "<li>Copiar o reutilizar el código fuente, el diseño o la marca, aunque el repositorio sea visible en GitHub.</li>"
         "<li>Eludir el registro o usar el servicio de forma que afecte su funcionamiento para los demás usuarios.</li></ul>"
         f"<p>Para solicitar una autorización escriba a {correo}.</p>"),
        ("fuentes", "Fuentes",
         f"<p>Compilación Jurídica de la DIAN — Normograma: {fuentes} (texto, notas de vigencia, concordancias, doctrina y jurisprudencia). "
         "Jurisprudencia: relatorías del Consejo de Estado (SAMAI, Mi Relatoría y relatoría tradicional), Sección Cuarta, y decisiones de la "
         "Corte Constitucional. Conceptos y orientaciones técnicas del Consejo Técnico de la Contaduría Pública. Marcos técnicos contables "
         "del Ministerio de Comercio, Industria y Turismo. Diario Oficial de la Imprenta Nacional de Colombia.</p>"),
        ("responsabilidad", "Exactitud y responsabilidad",
         "<p>El contenido se actualiza automáticamente contra las fuentes oficiales y puede contener errores u omisiones, o no reflejar todavía "
         f"un cambio reciente. {MARCA} no responde por decisiones tomadas con base en la consulta del sitio.</p>"),
        ("cuenta", "Cuenta y datos personales",
         "<p>El registro es gratuito. El tratamiento de sus datos se rige por la "
         '<a href="privacidad.html">política de tratamiento de datos personales</a>.</p>' if CUENTA_ACTIVA else
         "<p>El sitio no exige registro.</p>"),
        ("cambios", "Cambios y ley aplicable",
         f"<p>Estos términos pueden cambiar; la versión vigente es la publicada en esta página (versión {E(TERMINOS_VERSION)}). "
         "Se rigen por la ley colombiana.</p>"),
    ]


def pagina_terminos():
    secciones = terminos_secciones()
    cuerpo = (f"""<article class="articulo politica-datos">
<header class="art-cab"><p class="art-num">{MARCA}</p><h1>Términos de uso</h1></header>
<p class="bajada">Versión {E(TERMINOS_VERSION)}.</p>
"""
              + "\n".join(f'<section class="pol-sec"><h2 id="{a}"><span class="pol-num">{i}.</span> {E(t)}</h2>{h}\n</section>'
                          for i, (a, t, h) in enumerate(secciones, 1))
              + f"\n</article>\n<script>{POLITICA_JS}</script>")
    indice = "<ul>" + "".join(f'<li><a href="#{a}"><b>{i}.</b> {E(t)}</a></li>' for i, (a, t, _h) in enumerate(secciones, 1)) + "</ul>"
    (SITE / "terminos.html").write_text(
        pagina(f"Términos de uso — {MARCA}", f"Términos de uso y derechos de autor del Estatuto Tributario concordado de {MARCA}",
               cuerpo, "", BASE_URL + "terminos.html", clase="pag-politica", meta=DOCS["et"]["meta"],
               lateral=("Términos de uso", indice)), encoding="utf-8")


def advertencia_secciones() -> list:
    """Secciones de la advertencia de la herramienta (preliminar.html): lista de (ancla, título, html)."""
    return [
        ("consulta", "Es una herramienta de consulta",
         f"<p>El Estatuto Tributario concordado de {MARCA} reúne el Estatuto Tributario, el Decreto Único Reglamentario 1625 de 2016, "
         "la Resolución DIAN 227 de 2025 y el Marco Técnico Contable, y los relaciona con la doctrina de la DIAN, la jurisprudencia del "
         "Consejo de Estado y los conceptos del Consejo Técnico de la Contaduría Pública. Su propósito es informativo: facilitar la lectura "
         "y la búsqueda de las normas y de lo que se ha dicho sobre ellas.</p>"),
        ("oficial", "No sustituye las ediciones oficiales",
         "<p>El texto con validez jurídica es el publicado en el <b>Diario Oficial</b>. Los textos de este sitio se toman de compilaciones "
         "oficiales y se actualizan de forma automática, pero pueden presentar diferencias de forma, errores de transcripción u omisiones, "
         "o no reflejar todavía una modificación reciente.</p>"
         "<p>Antes de citar una norma o de tomar una decisión con base en ella, verifique su texto y su vigencia en la edición oficial. "
         "Si hay diferencias, prevalece siempre la edición oficial.</p>"),
        ("asesoria", "No constituye asesoría tributaria",
         "<p>Las concordancias, resúmenes, tesis, cifras y líneas de tiempo son ayudas de lectura. No son una opinión profesional sobre "
         "un caso concreto ni constituyen asesoría tributaria, contable o jurídica.</p>"
         "<p>Para resolver una situación particular, consulte a un contador público o a un abogado que conozca los hechos y analice las "
         "normas, la doctrina y la jurisprudencia aplicables.</p>"),
        ("doctrina", "Doctrina y jurisprudencia",
         "<p>Los conceptos y oficios de la DIAN, las sentencias del Consejo de Estado y de la Corte Constitucional y los conceptos del CTCP "
         "se muestran como referencia. Un concepto puede haber sido revocado, modificado o superado por normas o fallos posteriores, y "
         "una sentencia resuelve un caso concreto: revise su vigencia y su alcance antes de aplicarlos.</p>"),
        ("responsabilidad", "Responsabilidad",
         f"<p>{MARCA} no responde por las decisiones que se tomen con base en la consulta de este sitio. Las condiciones de uso del "
         'contenido están en los <a href="terminos.html">términos de uso</a>.</p>'),
    ]


def pagina_advertencia(meta):
    secciones = advertencia_secciones()
    cuerpo = (f"""<article class="articulo politica-datos">
<header class="art-cab"><p class="art-num">{MARCA}</p><h1>Advertencia</h1></header>
<p class="bajada">Esta es una herramienta de consulta. No sustituye las ediciones oficiales publicadas en el Diario Oficial ni constituye asesoría tributaria.</p>
"""
              + "\n".join(f'<section class="pol-sec"><h2 id="{a}"><span class="pol-num">{i}.</span> {E(t)}</h2>{h}\n</section>'
                          for i, (a, t, h) in enumerate(secciones, 1))
              + f"\n</article>\n<script>{POLITICA_JS}</script>")
    indice = "<ul>" + "".join(f'<li><a href="#{a}"><b>{i}.</b> {E(t)}</a></li>' for i, (a, t, _h) in enumerate(secciones, 1)) + "</ul>"
    (SITE / "preliminar.html").write_text(
        pagina(f"Advertencia — {MARCA}", "Herramienta de consulta: no sustituye las ediciones oficiales publicadas en el Diario Oficial ni constituye asesoría tributaria.",
               cuerpo, "", BASE_URL + "preliminar.html", clase="pag-politica", meta=meta, lateral=("Advertencia", indice)), encoding="utf-8")

def paginas_cuenta():
    """privacidad.html (política de tratamiento de datos, con su propio índice lateral) y acceso.html (regreso del ingreso con Google)."""
    if not CUENTA_ACTIVA:
        for f in ("privacidad.html", "acceso.html", "baja.html"):
            (SITE / f).unlink(missing_ok=True)
        return
    c = CUENTA
    secciones = politica_secciones(c)
    cuerpo = (f"""<article class="articulo politica-datos">
<header class="art-cab"><p class="art-num">{MARCA}</p><h1>Política de tratamiento de datos personales</h1></header>
<p class="bajada">Versión {E(c.get("version_politica", "1.0"))} · Ley 1581 de 2012 y Decreto 1074 de 2015 (Parte 2, Título 2, Capítulo 25).</p>
"""
              + "\n".join(f'<section class="pol-sec"><h2 id="{a}"><span class="pol-num">{i}.</span> {E(t)}</h2>{h}\n</section>'
                          for i, (a, t, h) in enumerate(secciones, 1))
              + f"\n</article>\n<script>{POLITICA_JS}</script>")
    indice = "<ul>" + "".join(f'<li><a href="#{a}"><b>{i}.</b> {E(t)}</a></li>' for i, (a, t, _h) in enumerate(secciones, 1)) + "</ul>"
    (SITE / "privacidad.html").write_text(
        pagina(f"Tratamiento de datos personales — {MARCA}", "Política de tratamiento de datos personales del Estatuto Tributario de Tribudata.co",
               cuerpo, "", BASE_URL + "privacidad.html", clase="pag-politica", meta=DOCS["et"]["meta"],
               lateral=("Política de datos personales", indice)), encoding="utf-8")
    (SITE / "acceso.html").write_text(f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>Ingresando… — {MARCA}</title>{TEMA_HEAD}<link rel="icon" href="{FAVICON}">
<style>body{{margin:0;min-height:100vh;display:grid;place-items:center;font:16px system-ui,sans-serif;background:#F4F5F7;color:#151C27}}
[data-tema="oscuro"] body{{background:#191A1A;color:#E6E7E5}}p{{max-width:420px;padding:24px;text-align:center;line-height:1.5}}</style>
</head><body><p id="m">Completando el ingreso…</p>
<script>window.ETC_CUENTA_CFG={CUENTA_JS};</script><script>{ACCESO_JS}</script></body></html>""", encoding="utf-8")
    (SITE / "baja.html").write_text(f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>Dejar de recibir novedades — {MARCA}</title>{TEMA_HEAD}<link rel="icon" href="{FAVICON}">
<style>body{{margin:0;min-height:100vh;display:grid;place-items:center;font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;background:#EEF1F5;color:#14202E}}
[data-tema="oscuro"] body{{background:#191A1A;color:#E6E7E5}}
.caja{{max-width:460px;margin:24px;padding:30px 28px;border-radius:14px;background:#fff;border:1px solid #DCE2EA;box-shadow:0 10px 30px rgba(14,26,43,.08)}}
[data-tema="oscuro"] .caja{{background:#222423;border-color:#343736;box-shadow:none}}
.marca{{font:700 15px Georgia,serif;color:#1D6FA3;margin:0 0 14px}}[data-tema="oscuro"] .marca{{color:#4DA3F7}}
h1{{font:600 25px/1.2 Georgia,"Times New Roman",serif;margin:0 0 10px}}p{{margin:0 0 14px}}
button{{font:600 15px system-ui,sans-serif;background:#1D6FA3;color:#fff;border:0;border-radius:9px;padding:12px 20px;cursor:pointer}}
button:disabled{{opacity:.6;cursor:progress}}a{{color:#1D6FA3}}[data-tema="oscuro"] a{{color:#4DA3F7}}
.nota{{font-size:13px;color:#5B6474;margin:16px 0 0}}[data-tema="oscuro"] .nota{{color:#A3A8A6}}</style>
</head><body><main class="caja"><p class="marca">{MARCA}</p><h1>Dejar de recibir las novedades</h1>
<p id="m">Confirma que ya no quieres recibir por correo el resumen de novedades del Estatuto Tributario. Tu cuenta y el acceso gratuito siguen igual.</p>
<button id="b" type="button">Confirmar</button>
<p class="nota">Puedes volver a activarlas escribiendo a <a href="mailto:{E(CUENTA.get("correo_remitente") or CUENTA.get("contacto") or "")}">{E(CUENTA.get("correo_remitente") or CUENTA.get("contacto") or "")}</a>. <a href="index.html">Ir al Estatuto</a></p></main>
<script>window.ETC_CUENTA_CFG={CUENTA_JS};</script><script>{BAJA_JS}</script></body></html>""", encoding="utf-8")


CUENTA = _cuenta_cfg()
CUENTA_ACTIVA = bool(CUENTA.get("supabase_url") and CUENTA.get("supabase_clave_publica")) or bool(CUENTA.get("demo"))
CUENTA_JS = json.dumps(CUENTA, ensure_ascii=False, separators=(",", ":"))


def _tg_nov() -> str:
    """Enlace al canal de Telegram en la bitácora (data/cuenta.json → telegram_canal), si está configurado."""
    try:
        url = json.loads((RAIZ / "data" / "cuenta.json").read_text(encoding="utf-8")).get("telegram_canal") or ""
    except Exception:  # noqa: BLE001
        url = ""
    return (f' Reciba cada resumen en el <a href="{E(url)}" target="_blank" rel="noopener">canal de Telegram de {MARCA}</a>.'
            if url.startswith("https://t.me/") else "")


TG_NOV = _tg_nov()
try:
    TG_URL = json.loads((RAIZ / "data" / "cuenta.json").read_text(encoding="utf-8")).get("telegram_canal") or ""
except Exception:  # noqa: BLE001
    TG_URL = ""
TG_URL = TG_URL if TG_URL.startswith("https://t.me/") else ""
CON_API = "--con-api" in sys.argv or os.environ.get("ET_API") == "1"   # api/ solo bajo pedido (futura IA)
IDS_BITACORA = json.loads((RAIZ / "data" / "cambios_ids.json").read_text(encoding="utf-8")) if (RAIZ / "data" / "cambios_ids.json").exists() else {}
DETALLE = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((RAIZ / "data" / "cambios_detalle").glob("*.json"))} \
    if (RAIZ / "data" / "cambios_detalle").exists() else {}


MESES_ES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def fecha_bitacora(f: str) -> str:
    """'2026-12-01 18:31' -> '1 de diciembre de 2026 · 6:31 p. m.'"""
    try:
        d = datetime.strptime(f, "%Y-%m-%d %H:%M")
    except ValueError:
        return f
    h = d.hour % 12 or 12
    return f"{d.day} de {MESES_ES[d.month - 1]} de {d.year} · {h}:{d.minute:02d} {'a. m.' if d.hour < 12 else 'p. m.'}"


_IDX_NOTAS = {}


def _indices_notas():
    """Índices para reconocer sentencias (radicado) y conceptos DIAN (número y año) dentro de las notas."""
    if not _IDX_NOTAS:
        rad, con = {}, {}
        for sid, f in JUR.items():
            r = re.sub(r"\D", "", f.get("rad", ""))
            if r:
                rad.setdefault(r, []).append(sid)
        for cid, c in CONC.items():
            m = re.match(r"\s*(Concepto|Oficio)\D*?(\d[\d.]*)\s+de\s+(\d{4})", c.get("rotulo", ""), re.I)
            if m:
                con.setdefault((int(m[2].replace(".", "")), m[3]), []).append((m[1].lower(), cid))
        _IDX_NOTAS.update(rad=rad, con=con)
    return _IDX_NOTAS


RE_NOTA_RAD = re.compile(r"(\d{5})\s*-?\s*(\d{2})\s*-?\s*(\d{2})\s*-?\s*(\d{3})\s*-?\s*(\d{4})\s*-?\s*(\d{5})\s*-?\s*(\d{2})(?:\s*\(\s*\d+\s*\))?"
                         r"(?:[^\n]{0,20}?\bde\s+(\d{1,2})\s+de\s+([a-záéíóú]+)\s+de\s+(\d{4}))?", re.I)
RE_NOTA_CON = re.compile(r"\b(Concepto|Oficio)(?:\s+(?:General|Unificado))?(?:\s+DIAN)?(?:\s+No\.?)?\s+(\d[\d.]*)\s+de\s+(\d{4})", re.I)
RE_NOTA_LISTA = re.compile(r"^\s*(\d{4})\s*:\s*(.+)$")


def _concepto(num: int, anio: str, tipo: str = ""):
    c = _indices_notas()["con"].get((num, anio), [])
    return next((cid for t, cid in c if t == tipo.lower()), c[0][1] if c else None)


def enlazar_nota(texto: str):
    """Parte una nota de los desplegables en fragmentos [texto, id] para abrir la sentencia o el concepto que cita."""
    idx, marcas = _indices_notas(), []
    for m in RE_NOTA_RAD.finditer(texto):
        sids = idx["rad"].get("".join(m.group(i) for i in range(1, 8)), [])
        if not sids:
            continue
        sid = sids[0]
        if len(sids) > 1 and m.group(10):
            try:
                iso = f"{m.group(10)}-{MESES_ES.index(m.group(9).lower()) + 1:02d}-{int(m.group(8)):02d}"
                sid = next((x for x in sids if JUR[x].get("fecha") == iso), sid)
            except ValueError:
                pass
        marcas.append((m.start(), m.end(), sid))
    for m in RE_NOTA_CON.finditer(texto):
        cid = _concepto(int(m[2].replace(".", "")), m[3], m[1])
        if cid:
            marcas.append((m.start(), m.end(), cid))
    ml = RE_NOTA_LISTA.match(texto)
    if ml and not marcas:                                  # '2026: 18246 ; 14281 ; …' (números de conceptos de ese año)
        base = ml.start(2)
        for m in re.finditer(r"\d[\d.]*", ml.group(2)):
            cid = _concepto(int(m.group().replace(".", "")), ml.group(1))
            if cid:
                marcas.append((base + m.start(), base + m.end(), cid))
    if not marcas:
        return None
    marcas.sort()
    frag, pos = [], 0
    for a, b, ref in marcas:
        if a < pos:
            continue
        if a > pos:
            frag.append([texto[pos:a], None])
        frag.append([texto[a:b], ref])
        pos = b
    if pos < len(texto):
        frag.append([texto[pos:], None])
    refs = {r for _t, r in frag if r}
    return [[texto, refs.pop()]] if len(refs) == 1 else frag      # una sola cita: toda la nota es el enlace


def detalle_enlazado(det: dict) -> dict:
    """Copia del detalle de una actualización con las notas enlazadas a sus sentencias y conceptos."""
    out = {}
    for aid, d in det.items():
        d = dict(d)
        if d.get("notas"):
            d["notas"] = {k: [x[:2] + ([f] if (f := enlazar_nota(x[1])) else []) for x in v] for k, v in d["notas"].items()}
        out[aid] = d
    return out


def cambios_visibles(cambios: list) -> list:
    """Quita de la bitácora los artículos cuyo único cambio fue de formato en el normograma (tablas, enlaces o estilos,
    sin cambios en el texto ni en las notas) y las actualizaciones que, sin ellos, no traen ninguna novedad."""
    from diferencias import slug_fecha
    out = []
    for c in cambios:
        det = DETALLE.get(slug_fecha(c.get("fecha", "0000-00-00 00:00")))
        if det:
            c = dict(c, modificados=[i for i in c.get("modificados", []) if det.get(i, {"sin_detalle": True})])
        x = dict(IDS_BITACORA.get(c.get("fecha", ""), {}), **c)
        if (x.get("nuevos") or x.get("modificados") or x.get("eliminados")
                or any(int(x.get(k) or 0) for k in ("doctrina_nuevos", "jurisprudencia_nuevas", "ctcp_nuevos"))):
            out.append(c)
    return out


def frase_bitacora(c: dict) -> str:
    """Resumen de una entrada de la bitácora: '4 artículos del ET, 16 conceptos DIAN y 32 sentencias'."""
    from correo_novedades import resumen_frase
    n_arts, n_elim = {}, len(c.get("eliminados", []))
    for i in c.get("nuevos", []) + c.get("modificados", []):
        try:
            n_arts[doc_de(i)] = n_arts.get(doc_de(i), 0) + 1
        except Exception:  # noqa: BLE001
            pass
    frase = resumen_frase(n_arts, int(c.get("doctrina_nuevos") or 0), int(c.get("jurisprudencia_nuevas") or 0), int(c.get("ctcp_nuevos") or 0))
    if n_elim:
        frase = (frase + " · " if frase != "sin cambios" else "") + f"{n_elim} retirados de la compilación"
    return frase


_MTC_CONC: dict = {}


def conceptos_mtc() -> dict:
    """Fichas de todos los conceptos del CTCP del Marco Técnico Contable (incluye los que no tratan asuntos tributarios)."""
    if not _MTC_CONC:
        for f in sorted((RAIZ / "data" / "mtc" / "conceptos").glob("*.json")):
            try:
                _MTC_CONC.update(json.loads(f.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001
                pass
    return _MTC_CONC


def bitacora_entrada(c: dict, abierta: bool = False) -> str:
    """Una actualización de la bitácora: fecha y resumen; con (+) se despliegan los segmentos por fuente, cada uno con su
    propio (+) y su número de novedades a la vista, y cada artículo modificado con un (+) que muestra qué cambió."""
    from correo_novedades import contra, corto, fecha_larga, problema_sentencia, resumen_doctrina, tema_doctrina, tema_sentencia
    from diferencias import slug_fecha
    c = dict(IDS_BITACORA.get(c.get("fecha", ""), {}), **c)   # ids reconstruidos para entradas antiguas
    slug = slug_fecha(c.get("fecha", "0000-00-00 00:00"))
    det = DETALLE.get(slug, {})
    por_doc = {d: {"nuevo": [], "mod": [], "elim": []} for d in DOCINFO}
    for tipo, clave in (("nuevo", "nuevos"), ("mod", "modificados"), ("elim", "eliminados")):
        for i in c.get(clave, []):
            try:
                por_doc[doc_de(i)][tipo].append(i)
            except Exception:  # noqa: BLE001
                pass
    n_doc, n_jur, n_ctcp = (int(c.get("doctrina_nuevos") or 0), int(c.get("jurisprudencia_nuevas") or 0), int(c.get("ctcp_nuevos") or 0))
    frase = frase_bitacora(c)

    def etiqueta_cambio(d: dict) -> str:
        if d is None:
            return ""
        partes = []
        if "texto" in d:
            partes.append("texto")
        n = d.get("notas") or {}
        if n.get("agregadas"):
            k = len(n["agregadas"])
            partes.append(f"+{k} {'nota' if k == 1 else 'notas'}")
        if n.get("retiradas"):
            k = len(n["retiradas"])
            partes.append(f"−{k} {'nota' if k == 1 else 'notas'}")
        if "derogado" in d:
            partes.append("vigencia")
        return " · ".join(partes) or "formato"

    def art_li(i, tipo):
        if i not in ARTS:
            return f"<li>{E(i)}</li>"
        cab = (f'<a href="{ruta(i)}"><b>{E(etiqueta_art(ARTS[i]))}</b></a>'
               f'<span class="tema">{E(oracion(ARTS[i]["epigrafe"])[:120])}</span>')
        if tipo == "mod" and i in det:
            return (f'<li class="art-li" id="n-{slug}-{E(i)}"><details class="art-dif" data-f="{slug}" data-id="{E(i)}"><summary>'
                    f'<span class="art-enc">{cab}</span><span class="dif-tipo">{E(etiqueta_cambio(det[i]))}</span>'
                    f'<span class="mas mas-peq" aria-hidden="true"></span><span class="sr">Ver qué cambió</span></summary>'
                    f'<div class="dif"><p class="dif-nota">Cargando…</p></div></details></li>')
        return f'<li id="n-{slug}-{E(i)}">{cab}</li>'

    def segmento(clave, badge, nombre, cuenta, cuerpo):
        return (f'<details class="seg seg-{clave}" id="n-{slug}-{clave}"><summary><span class="seg-tit"><span class="badge badge-{clave}">{E(badge)}</span> '
                f'{E(nombre)}</span><span class="seg-cuenta">{cuenta}</span><span class="mas" aria-hidden="true"></span></summary>'
                f'<div class="seg-cuerpo">{cuerpo}</div></details>')

    segs = []
    for d, v in por_doc.items():
        if not any(v.values()):
            continue
        partes, cuenta = [], []
        for tipo, tit, uno, varios in (("nuevo", "Nuevos", "nuevo", "nuevos"), ("mod", "Modificados (texto o desplegables)", "modificado", "modificados"),
                                       ("elim", "Retirados de la compilación", "retirado", "retirados")):
            if v[tipo]:
                n = len(v[tipo])
                cuenta.append(f"{miles(n)} {uno if n == 1 else varios}")
                ayuda = ' <span class="seg-ayuda">Pulse + junto a cada artículo para ver qué cambió.</span>' if tipo == "mod" and det else ""
                partes.append(f'<h4>{tit}{ayuda}</h4><ul class="lista-cambios">{"".join(art_li(i, tipo) for i in v[tipo])}</ul>')
        total = sum(len(x) for x in v.values())
        segs.append(segmento(d, DOCINFO[d]["corto"], DOCINFO[d]["nombre"],
                             f'{miles(total)} {"artículo" if total == 1 else "artículos"} <small>({", ".join(cuenta)})</small>', "".join(partes)))
    ver = "index.html?ver="
    if n_doc:
        ids = [i for i in c.get("doctrina_ids", []) if i in CONC]
        lis = "".join(f'<li id="n-{slug}-{E(i)}"><a class="ref" data-ref="{E(i)}" href="{ver}{E(i)}"><b>{E(CONC[i].get("rotulo", i))}</b></a> <span class="fecha">{E(CONC[i].get("fecha", ""))}</span>'
                      f'<span class="tema">{E(tema_doctrina(CONC[i].get("tema", "")))}</span>'
                      + (f'<span class="sintesis">{E(resumen_doctrina(CONC[i]))}</span>' if resumen_doctrina(CONC[i]) else "") + '</li>'
                      for i in ids)
        segs.append(segmento("doc", "DIAN", "Doctrina DIAN", f'{miles(n_doc)} {"concepto u oficio" if n_doc == 1 else "conceptos y oficios"}',
                             f'<ul class="lista-cambios">{lis}</ul>' if lis else '<p class="seg-n">El detalle de esta actualización no quedó registrado.</p>'))
    if n_jur:
        ids = [i for i in c.get("jurisprudencia_ids", []) if i in JUR]
        lis = "".join(f'<li id="n-{slug}-{E(i)}"><a class="ref" data-ref="{E(i)}" href="{ver}{E(i)}"><b>Sentencia {E(JUR[i].get("interno") or JUR[i].get("rad") or "")}</b></a> '
                      f'<span class="fecha">{E(fecha_larga(JUR[i].get("fecha", "")))} · {E(corto(contra(JUR[i]), 90))}</span>'
                      f'<span class="tema">{E(tema_sentencia(JUR[i]))}</span>'
                      + (f'<span class="sintesis"><i>Problema jurídico:</i> {E(problema_sentencia(JUR[i]))}</span>' if problema_sentencia(JUR[i])
                         else (f'<span class="sintesis">{E(corto(JUR[i].get("extracto") or "", 240))}</span>' if JUR[i].get("extracto") else "")) + '</li>'
                      for i in ids)
        segs.append(segmento("jur", "CE", "Consejo de Estado · Sección Cuarta", f'{miles(n_jur)} {"sentencia" if n_jur == 1 else "sentencias"}',
                             f'<ul class="lista-cambios">{lis}</ul>' if lis else '<p class="seg-n">El detalle de esta actualización no quedó registrado.</p>'))
    if n_ctcp:
        mtcc = conceptos_mtc()
        ids = [i for i in c.get("ctcp_ids", []) if i in CTCP or i in mtcc]

        def li_mtc(i):   # concepto que no trata asuntos tributarios: solo está en el Marco Técnico Contable
            f = mtcc[i]
            return (f'<li id="n-{slug}-{E(i)}"><a class="ref" data-ref="{E(i)}" href="{ver}{E(i)}"><b>{E(f.get("r") or i)}</b></a> '
                    f'<span class="fecha">{E(f.get("f", ""))} · Marco Técnico Contable</span>'
                    f'<span class="tema">{E(corto(f.get("t") or "", 150))}</span>'
                    + (f'<span class="sintesis">{E(corto(f.get("rs") or "", 260))}</span>' if f.get("rs") else "") + '</li>')
        lis = "".join(li_mtc(i) if i not in CTCP else (f'<li id="n-{slug}-{E(i)}"><a class="ref" data-ref="{E(i)}" href="{ver}{E(i)}"><b>Concepto {E(str(CTCP[i].get("num", "")))} de {E(str(CTCP[i].get("anio", "")))}</b></a> '
                      f'<span class="tema">{E(corto(CTCP[i].get("tema") or "", 150))}</span>'
                      + (f'<span class="sintesis">{E(corto(CTCP[i].get("resumen") or "", 260))}</span>' if CTCP[i].get("resumen") else "") + '</li>')
                      for i in ids)
        segs.append(segmento("ctcp", "CTCP", "Consejo Técnico de la Contaduría Pública", f'{miles(n_ctcp)} {"concepto" if n_ctcp == 1 else "conceptos"}',
                             f'<ul class="lista-cambios">{lis}</ul>' if lis else '<p class="seg-n">El detalle de esta actualización no quedó registrado.</p>'))
    return (f'<details class="cambio" id="n-{slug}"{" open" if abierta else ""}><summary>'
            f'<span class="cambio-txt"><span class="cambio-fecha">{E(fecha_bitacora(c.get("fecha", "")))}</span>'
            f'<span class="cambio-res">{E(frase[:1].upper() + frase[1:])}</span>'
            f'<span class="cambio-corte">Corte del normograma: {E(c.get("corte", ""))}</span></span>'
            f'<span class="cambio-mas" aria-hidden="true"></span></summary>'
            f'<div class="cambio-det">{"".join(segs) or "<p>Sin detalle registrado.</p>"}</div></details>')


BITACORA_JS = r"""(function(){var cache={};
function esc(t){return String(t).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function nota(x){if(!x[2])return esc(x[1]);return x[2].map(function(f){return f[1]?'<a class="ref nota-ref" data-ref="'+esc(f[1])+'" href="index.html?ver='+encodeURIComponent(f[1])+'" title="Ver la ficha sin salir de la página">'+esc(f[0])+'</a>':esc(f[0])}).join('')}
function pinta(d){if(!d)return '<p class="dif-nota">No hay detalle registrado para este artículo.</p>';var h='';
 if(d.derogado!==undefined)h+='<p class="dif-nota">'+(d.derogado?'Quedó marcado como derogado.':'Ya no figura como derogado.')+'</p>';
 if(d.texto){h+='<h5>Cambios en el texto</h5><p class="dif-texto">'+d.texto.map(function(f){return f[0]==='-'?'<del>'+esc(f[1])+'</del>':f[0]==='+'?'<ins>'+esc(f[1])+'</ins>':f[0]==='…'?'<span class="dif-corte">[…]</span> ':esc(f[1])}).join('')+'</p>'+
   '<p class="dif-ley"><del>Texto retirado</del> <ins>Texto agregado</ins></p>'}
 if(d.notas){[['agregadas','Notas agregadas en los desplegables'],['retiradas','Notas retiradas de los desplegables']].forEach(function(p){var L=d.notas[p[0]]||[];if(!L.length)return;var g={},o=[];
   L.forEach(function(x){var s=x[0]||'Notas';if(!g[s]){g[s]=[];o.push(s)}g[s].push(nota(x))});h+='<h5>'+p[1]+'</h5>';
   o.forEach(function(s){h+='<p class="dif-sec">'+esc(s)+'</p><ul class="dif-'+p[0]+'">'+g[s].map(function(x){return '<li>'+x+'</li>'}).join('')+'</ul>'})})}
 if(!h)h='<p class="dif-nota">El normograma solo cambió el formato (tablas, enlaces o estilos); el texto y las notas del artículo siguen iguales.</p>';
 return h}
function irA(){var id=decodeURIComponent(location.hash.slice(1));if(!/^n-/.test(id))return;var el=document.getElementById(id);if(!el)return;
 for(var p=el;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;
 if(el.tagName==='DETAILS')el.open=true;var ad=el.querySelector&&el.querySelector('details.art-dif');if(ad)ad.open=true;
 setTimeout(function(){el.scrollIntoView({block:'start'});el.classList.add('destacado');setTimeout(function(){el.classList.remove('destacado')},2600)},60)}
document.addEventListener('toggle',function(e){var d=e.target;if(!d.classList||!d.classList.contains('art-dif')||!d.open||d.getAttribute('data-ok'))return;
 d.setAttribute('data-ok','1');var f=d.getAttribute('data-f'),c=d.querySelector('.dif');
 (cache[f]=cache[f]||fetch('data/cambios/'+f+'.json').then(function(r){if(!r.ok)throw new Error(r.status);return r.json()}))
 .then(function(j){c.innerHTML=pinta(j[d.getAttribute('data-id')])})
 .catch(function(){delete cache[f];d.removeAttribute('data-ok');c.innerHTML='<p class="dif-nota">No se pudo cargar el detalle. Cierre y vuelva a abrir para reintentar.</p>'})},true);
irA();window.addEventListener('hashchange',irA);
})();"""

MTC_PIE = ("<p><b>Marco Técnico Contable:</b> Ley 1314 de 2009 y Decreto 2420 de 2015 tomados de la compilación jurídica de Colpensiones; "
           "índices de las NIIF, la NIIF para las Pymes y las NIA construidos sobre las compilaciones normativas oficiales del CTCP "
           "(los textos internacionales son de la Fundación IFRS y de IFAC y se consultan en esos PDF); conceptos y orientaciones técnicas "
           "del Consejo Técnico de la Contaduría Pública (ctcp.gov.co). Vigencias revisadas contra la normatividad vigente de MinCIT.</p>\n    ")


def pagina(titulo, desc, cuerpo, prefijo, canonical, clase="", extra_head="", doc="et", meta=None, lateral=None):
    corte = E(meta["corte_normograma"]) if meta else ""
    if lateral:     # índice propio de la página (p. ej. la política de datos): títulos enlazados, sin el árbol ni la búsqueda del Estatuto
        aside = f"""  <aside id="lateral" class="lateral lateral-doc" aria-label="{E(lateral[0])}: contenido">
    <div class="lateral-cab"><span>{E(lateral[0])}</span></div>
    <nav class="arbol-lateral indice-doc">{lateral[1]}</nav>
  </aside>"""
    else:
        aside = f"""  <aside id="lateral" class="lateral" aria-label="Índice del documento">
    <div class="lateral-cab">
      <span>{E(DOCINFO[doc]['nombre'])}</span>
      <label class="chk"><input type="checkbox" id="ocultar-derogados"> Ocultar derogados</label>
      <input type="search" class="filtro-indice" data-arbol="#arbol" placeholder="Buscar en el índice: número o tema…" aria-label="Buscar en el índice" autocomplete="off">
      <p class="filtro-cuenta" aria-live="polite"></p>
    </div>
    <nav id="arbol" class="arbol-lateral"><p class="cargando">Cargando índice…</p></nav>
  </aside>"""
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(titulo)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{E(canonical)}">
<meta property="og:site_name" content="{MARCA}">
<meta property="og:title" content="{E(titulo)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:type" content="article">
<meta property="og:url" content="{E(canonical)}">
{FUENTES.format(p=prefijo)}
<link rel="icon" href="{FAVICON}">
{TEMA_HEAD}
<link rel="stylesheet" href="{prefijo}assets/estilos.css">
{extra_head}
{INTRO_HEAD if clase == "pag-portada" else ""}
</head>
<body class="{clase}" data-prefijo="{prefijo}" data-doc="{doc}">
{INTRO if clase == "pag-portada" else ""}
<a class="saltar" href="#contenido">Saltar al contenido</a>
<header class="barra">
  <div class="barra-in">
    <button class="btn-menu" aria-label="Abrir índice" aria-controls="lateral" aria-expanded="false"><span></span><span></span><span></span></button>
    <a class="marca" href="{prefijo}index.html">{LOGO}<span class="marca-txt"><b>{MARCA}</b><small class="lema">Analytics and Taxes</small></span></a>
    {diseno.menu(prefijo, NOV)}
    <form class="buscador-barra" action="{prefijo}index.html" method="get" role="search" autocomplete="off">
      <input type="search" name="q" placeholder="Buscar artículo, concepto o tema" aria-label="Buscar en el Estatuto Tributario, el Decreto 1625, la Resolución 227, la doctrina DIAN, el Consejo de Estado y el CTCP" aria-autocomplete="list">
    </form>
    <div class="barra-acc">{diseno.VOLVER}{BTN_TEMA}{'<span class="cuenta-barra"></span>' if CUENTA_ACTIVA else ''}
    <a class="btn-inicio" href="{prefijo}index.html" title="Volver al inicio">{CASA}<span>Inicio</span></a></div>
  </div>
</header>
<div class="marco">
{aside}
  <main id="contenido" class="principal">
{cuerpo}
  </main>
</div>
{diseno.pie(prefijo, meta["corte_normograma"] if meta else "", TG_URL, CUENTA_ACTIVA, MTC_PIE if clase == "pag-mtc" else "")}
{diseno.NOV_JS}
<script>window.ETC_DOCS={DOCS_JS};</script>
<script src="{prefijo}assets/app.js" defer></script>{f'<script>window.ETC_CUENTA_CFG={CUENTA_JS};</script><script src="{prefijo}assets/cuenta.js" defer></script>' if CUENTA_ACTIVA else ''}
</body>
</html>
"""


# ------------------------------------------------------------------ desplegables
FILTROS = [
    ("concordia", "Concordancias entre normas"),
    ("doctrinadian", "Conceptos DIAN que lo citan"),
    ("jurce", "Sentencias del Consejo de Estado"),
    ("ctcp", "Conceptos del CTCP"),
    ("vigencia", "Notas de vigencia"),
    ("concordancias", "Concordancias"),
    ("doctrina", "Doctrina"),
    ("jurisprudencia", "Jurisprudencia"),
    ("anterior", "Legislación anterior"),
    ("editor", "Notas del editor"),
]


def clasificar(etiqueta: str, clase: str = "") -> str:
    e = norm(etiqueta)
    for clave, tipo in (("doctrina", "doctrina"), ("jurisprudencia", "jurisprudencia"), ("concordancia", "concordancias"),
                        ("anterior", "anterior"), ("editor", "editor")):
        if clave in e:
            return tipo
    return "vigencia"


def render_bloques(bloques, prefijo, graf, doc):
    out = []
    for b in bloques:
        if b["tipo"] == "texto":
            out.append(f'<div class="texto-norma">{resolver(b["html"], prefijo, graf, doc)}</div>')
        else:
            tipo = clasificar(b["etiqueta"], b["clase"])
            out.append(
                f'<details class="desp desp-{tipo}" data-tipo="{tipo}"><summary><span class="desp-et">{E(b["etiqueta"])}</span></summary>'
                f'<div class="desp-cont">{resolver(b["html"], prefijo, graf, doc)}</div></details>'
            )
    return "\n".join(out)


RANGO = {"et": 0, "dur": 1, "r227": 2}
ETQ_REL = {"reglamenta": ("Reglamenta", "Lo invoca al comienzo o en su epígrafe: lo desarrolla o reglamenta"),
           "cita": ("Cita", "Lo menciona de paso en su texto"),
           "concordancia": ("Concordancia", "Relación señalada por el editor del normograma")}


def tipo_rel(x: str, y: str) -> str:
    """Tipo de relación entre dos artículos de normas distintas (se mira desde el de menor rango)."""
    dx, dy = doc_de(x), doc_de(y)
    bajo, alto = (x, y) if RANGO.get(dx, 9) > RANGO.get(dy, 9) else (y, x)
    return TIPOREL.get((bajo, alto), "concordancia")


def bloque_concordia(a, prefijo):
    doc = doc_de(a["id"])
    out = []
    for otro in DOCINFO:
        lista = REL.get(a["id"], {}).get(otro, [])
        if otro == doc or not lista:
            continue
        verbo = "Reglamentación en" if doc == "et" else "Concordancia con"
        titulo = f'{verbo} {E(DOCINFO[otro]["con_articulo"])} <span class="cuenta">{len(lista)}</span>'
        prioridad = {"reglamenta": 0, "concordancia": 1, "cita": 2}
        lista = sorted(lista, key=lambda oid: prioridad[tipo_rel(a["id"], oid)])  # estable: conserva el orden de la norma
        cuenta = {}
        items = []
        for oid in lista:
            o = ARTS[oid]
            t = tipo_rel(a["id"], oid)
            cuenta[t] = cuenta.get(t, 0) + 1
            url = f"{prefijo}{ruta(oid)}"
            der = ' <span class="etiqueta-estado derogado">Derogado</span>' if o["derogado"] else ""
            items.append(
                f'<li data-rel="{t}"><a class="ref" data-ref="{oid}" href="{url}"><span class="rel rel-{t}" title="{ETQ_REL[t][1]}">{ETQ_REL[t][0]}</span>'
                f'<span class="badge badge-{otro}">{E(etiqueta_art(o))}</span> '
                f'{E(oracion(sin_notas(o["epigrafe"])) or "Sin epígrafe")}{der}</a>'
                f'<a class="nt" href="{url}" target="_blank" rel="noopener" title="Abrir en pestaña nueva" aria-label="Abrir {E(etiqueta_art(o))} en pestaña nueva">↗</a></li>'
            )
        plural = {"reglamenta": ("reglamenta", "reglamentan"), "cita": ("cita", "citan"), "concordancia": ("concordancia del editor", "concordancias del editor")}
        resumen = " · ".join(f"{cuenta[k]} {plural[k][0] if cuenta[k] == 1 else plural[k][1]}" for k in ("reglamenta", "cita", "concordancia") if cuenta.get(k))
        ayuda = f'<p class="ayuda">{resumen}. Clic: vista rápida sin salir de la página · ↗: abrir en pestaña nueva</p>'
        out.append(f'<details class="desp desp-concordia conc-{otro}" data-tipo="concordia"><summary><span class="desp-et">⇄ {titulo}</span></summary>'
                   f'<div class="desp-cont">{ayuda}<ul class="lista-concordia">{"".join(items)}</ul></div></details>')
    return "\n".join(out)


def lista_refs(ids, prefijo, tope=80):
    """Lista compacta de artículos (vista rápida al hacer clic)."""
    li = "".join(f'<li><a class="ref" data-ref="{x}" href="{prefijo}{ruta(x)}" title="{E(oracion(sin_notas(ARTS[x]["epigrafe"]))[:120])}">'
                 f'{E(ARTS[x]["numero"])}</a></li>' for x in ids[:tope] if x in ARTS)
    mas = f'<li class="mas-refs">y {len(ids) - tope} más</li>' if len(ids) > tope else ""
    return f'<ul class="refs-lista">{li}{mas}</ul>'


def panel_cifras(a, prefijo) -> str:
    """Panel lateral del artículo: reformas, concordancias, doctrina, sentencias y remisiones (a / desde)."""
    aid, doc = a["id"], doc_de(a["id"])
    nmod, anio = modificaciones(a)
    MODS[aid] = nmod
    filas = []
    if a["derogado"]:
        filas.append(('<span class="est est-derogado">Derogado</span>', ""))
    elif nmod:
        filas.append((f"<b>{nmod}</b>", f'{"reforma" if nmod == 1 else "reformas"} · última en {anio}'))
    else:
        filas.append(('<span class="est est-vigente">Vigente</span>', "sin reformas registradas"))
    for otro in DOCINFO:
        lst = REL.get(aid, {}).get(otro, [])
        if otro != doc and lst:
            nreg = sum(1 for x in lst if tipo_rel(aid, x) == "reglamenta")
            extra = f" · {nreg} {'reglamenta' if nreg == 1 else 'reglamentan'}" if nreg else ""
            donde = {"et": "artículos del Estatuto", "dur": "artículos del DUR 1625", "r227": "artículos de la Res. 227"}.get(otro, DOCINFO[otro]["corto"])
            filas.append((f'<a href="#" data-ir="conc-{otro}"><b>{len(lst)}</b></a>', f'{donde}{extra}'))
    nd, nj, nt = len(DOCT.get(aid, [])), len(JURA.get(aid, [])), len(CTCPA.get(aid, []))
    if nd:
        filas.append((f'<a href="#" data-ir="desp-doctrinadian"><b>{miles(nd)}</b></a>', "conceptos DIAN"))
    if nj:
        filas.append((f'<a href="#" data-ir="desp-jurce"><b>{miles(nj)}</b></a>', "sentencias del Consejo de Estado"))
    if nt:
        filas.append((f'<a href="#" data-ir="desp-ctcp"><b>{miles(nt)}</b></a>', "conceptos del CTCP" if nt > 1 else "concepto del CTCP"))
    cifras = "".join(f'<div class="cifra"><dt>{v}</dt><dd>{t}</dd></div>' for v, t in filas)
    remite, citan = REFS.get(aid, []), CITADO.get(aid, [])
    refs = ""
    if remite:
        refs += f'<details class="refs"><summary>Remite a <b>{len(remite)}</b></summary>{lista_refs(remite, prefijo)}</details>'
    if citan:
        refs += f'<details class="refs"><summary>Citado por <b>{len(citan)}</b></summary>{lista_refs(citan, prefijo)}</details>'
    return (f'<aside class="art-aside" aria-label="Cifras del artículo"><div class="aside-in">'
            f'<p class="aside-tit">Cifras</p><dl class="cifras-art">{cifras}</dl>{refs}'
            f'<nav class="toc" aria-label="En este artículo" hidden><p class="aside-tit">En este artículo</p><ol></ol></nav>'
            f'</div></aside>')


def tema_limpio(t: str) -> str:
    t = re.sub(r"^\(Tributario\)\s*", "", t or "")
    t = re.sub(r"^\(Int\.?\s*[\w.\-]+\)\s*", "", t)
    return t.strip()


def url_concepto(cid: str) -> str:
    return f"{BASE_DOCS}{cid[2:]}.htm"


def cargar_doctrina():
    carpeta = RAIZ / "data" / "doctrina"
    if not carpeta.exists():
        return
    for f in sorted(carpeta.glob("*.json")):
        CONC.update(json.loads(f.read_text(encoding="utf-8")))
    pref = {k: v["prefijo"] for k, v in DOCINFO.items()}
    for cid, c in CONC.items():
        citas = set()
        for e in c.get("enlaces", []):
            d, _, ancla = e.partition("#")
            v = ANCLAS.get(d, {}).get(ancla)
            if v and v.startswith("art/"):
                citas.add(v[4:])
        for mnc in c.get("menciones", []):
            d, _, num = mnc.partition(":")
            aid = pref.get(d, "") + (num.lower() if "." in num else num)
            if aid in ARTS:
                citas.add(aid)
        CITA[cid] = citas
    # concordancias del editor (desplegables "Doctrina Concordante" de las normas) hacia conceptos del catálogo
    for aid, a in ARTS.items():
        for b in a["bloques"]:
            for stem in re.findall(r'href="https://normograma\.dian\.gov\.co/dian/compilacion/docs/([^"#]+)\.htm', b["html"]):
                if "c-" + stem in CONC:
                    CITA.setdefault("c-" + stem, set()).add(aid)
    for cid, citas in CITA.items():
        for aid in citas:
            DOCT.setdefault(aid, []).append(cid)
    clave = lambda cid: (CONC[cid].get("anio", 0), int(re.sub(r"\D", "", CONC[cid].get("rotulo", "0"))[:9] or 0))
    for aid in DOCT:
        DOCT[aid].sort(key=clave, reverse=True)
    for cid in CITA:
        CITA[cid] = sorted(CITA[cid], key=lambda x: (list(DOCINFO).index(doc_de(x)), x))


def bloque_doctrina(a, prefijo, limite=400):
    lista = DOCT.get(a["id"], [])
    if not lista:
        return ""
    items = []
    for cid in lista[:limite]:
        c = CONC[cid]
        url = url_concepto(cid)
        items.append(f'<li><a class="ref" data-ref="{cid}" href="{VER}{cid}"><span class="badge badge-doc">{E(c.get("rotulo", ""))}</span> '
                     f'{E(tema_limpio(c.get("tema", ""))[:220])}{chip_estado(estado_concepto(c.get("nota", "")))}</a>'
                     f'<a class="nt" href="{url}" target="_blank" rel="noopener" title="Texto completo en el normograma DIAN">↗</a></li>')
    mas = (f'<p class="ayuda">Se muestran los {limite} más recientes de {miles(len(lista))}. Use el buscador con el filtro '
           f'«Doctrina DIAN» para ver el resto.</p>') if len(lista) > limite else ""
    return (f'<details class="desp desp-doctrinadian" data-tipo="doctrinadian"><summary><span class="desp-et">§ Conceptos y oficios DIAN que lo citan '
            f'<span class="cuenta">{miles(len(lista))}</span></span></summary><div class="desp-cont">'
            f'<p class="ayuda">Del más reciente al más antiguo · Clic: problema, tesis y extracto sin salir de la página · ↗: texto completo en el normograma</p>'
            f'<ul class="lista-concordia lista-doctrina">{"".join(items)}</ul>{mas}</div></details>')


sys.path.insert(0, str(Path(__file__).resolve().parent))
from jurisprudencia import url_samai, url_sentencia as url_oficial  # noqa: E402

TEXTOS = {p.stem: p for p in (RAIZ / "data" / "sentencias").rglob("*.html")} if (RAIZ / "data" / "sentencias").exists() else {}


def pagina_sentencia(f: dict) -> str:
    """Ruta (relativa a la raíz del sitio) de la página propia de la sentencia, si es de la relatoría tradicional."""
    return f"sentencias/{f['nr']}.html" if f.get("nr") else ""


def url_sentencia(f: dict, prefijo: str = "") -> str:
    pg = pagina_sentencia(f)
    return prefijo + pg if pg else url_oficial(f)

MESES_ES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def fecha_es(iso: str) -> str:
    try:
        a, m, d = iso.split("-")
        return f"{int(d)} de {MESES_ES[int(m) - 1]} de {a}"
    except Exception:
        return iso


def rad_fmt(rad: str) -> str:
    r = re.sub(r"\D", "", rad or "")
    return f"{r[:5]}-{r[5:7]}-{r[7:9]}-{r[9:12]}-{r[12:16]}-{r[16:21]}-{r[21:]}" if len(r) == 23 else rad


def rotulo_sentencia(f: dict) -> str:
    anio = f.get("fecha", "")[:4]
    base = "Sentencia de unificación" if f.get("tipo", "").startswith("Sentencia de unif") else "Sentencia"
    return f"{base} {f['interno']} de {anio}" if f.get("interno") else f"{base} de {fecha_es(f.get('fecha', ''))}"


def titulo_sentencia(f: dict) -> str:
    if f.get("problemas"):
        return f["problemas"][0][0]
    d = f.get("titulo") or (f.get("descriptores") or "").split(" / ")[0]
    cab, _, det = d.partition(" - ")
    t = oracion(cab.strip()) + (f" — {det.strip()}" if det.strip() else "")
    return t or rotulo_sentencia(f)


def cargar_jurisprudencia():
    carpeta = RAIZ / "data" / "jurisprudencia"
    if not carpeta.exists():
        return
    for f in sorted(carpeta.glob("*.json")):
        JUR.update(json.loads(f.read_text(encoding="utf-8")))
    pref = {k: v["prefijo"] for k, v in DOCINFO.items()}
    for sid, f in JUR.items():
        citas = set()
        for mnc in f.get("menciones", []):
            d, _, num = mnc.partition(":")
            aid = pref.get(d, "") + (num.lower() if "." in num else num)
            if aid in ARTS:
                citas.add(aid)
        CITAJ[sid] = sorted(citas, key=lambda x: (list(DOCINFO).index(doc_de(x)), x))
        for aid in citas:
            JURA.setdefault(aid, []).append(sid)
    for aid in JURA:
        JURA[aid].sort(key=lambda sid: (JUR[sid].get("fecha", ""), sid), reverse=True)


def bloque_jurisprudencia(a, limite=300):
    lista = JURA.get(a["id"], [])
    if not lista:
        return ""
    items = []
    for sid in lista[:limite]:
        f = JUR[sid]
        url = url_sentencia(f, "../")
        items.append(f'<li><a class="ref" data-ref="{sid}" href="{VER}{sid}"><span class="badge badge-jur">{E(rotulo_sentencia(f))}</span> '
                     f'{E(titulo_sentencia(f)[:230])}{chip_estado(decision_corta(f.get("decision", "")))}</a>'
                     f'<a class="nt" href="{E(url)}" target="_blank" rel="noopener" title="Abrir la sentencia en una pestaña nueva">↗</a></li>')
    mas = (f'<p class="ayuda">Se muestran las {limite} más recientes de {miles(len(lista))}. Use el buscador con el filtro '
           f'«Consejo de Estado» para ver el resto.</p>') if len(lista) > limite else ""
    return (f'<details class="desp desp-jurce" data-tipo="jurce"><summary><span class="desp-et">⚖ Sentencias del Consejo de Estado que lo aplican '
            f'<span class="cuenta">{miles(len(lista))}</span></span></summary><div class="desp-cont">'
            f'<p class="ayuda">Sección Cuarta · de la más reciente a la más antigua · Clic: problema jurídico, tesis y decisión sin salir de la página · ↗: texto de la sentencia</p>'
            f'<ul class="lista-concordia lista-jur">{"".join(items)}</ul>{mas}</div></details>')


def rotulo_ctcp(f: dict) -> str:
    return f.get("rotulo") or f"Concepto CTCP {f['num']} de {f['anio']}"


def cargar_ctcp():
    carpeta = RAIZ / "data" / "ctcp"
    if not carpeta.exists():
        return
    for f in sorted(carpeta.glob("*.json")):
        CTCP.update(json.loads(f.read_text(encoding="utf-8")))
    pref = {k: v["prefijo"] for k, v in DOCINFO.items()}
    for tid, f in CTCP.items():
        citas = set()
        for mnc in f.get("menciones", []):
            d, _, num = mnc.partition(":")
            aid = pref.get(d, "") + (num.lower() if "." in num else num)
            if aid in ARTS:
                citas.add(aid)
        CITAT[tid] = sorted(citas, key=lambda x: (list(DOCINFO).index(doc_de(x)), x))
        for aid in citas:
            CTCPA.setdefault(aid, []).append(tid)
    for aid in CTCPA:
        CTCPA[aid].sort(key=lambda t: (CTCP[t].get("fecha", ""), t), reverse=True)


def estado_ctcp(f: dict) -> str:
    return "Traslado a la DIAN" if f.get("traslado") else ""


def bloque_ctcp(a, limite=300):
    lista = CTCPA.get(a["id"], [])
    if not lista:
        return ""
    items = []
    for tid in lista[:limite]:
        f = CTCP[tid]
        items.append(f'<li><a class="ref" data-ref="{tid}" href="{VER}{tid}"><span class="badge badge-ctcp">{E(rotulo_ctcp(f))}</span> '
                     f'{E(oracion(f.get("tema", ""))[:220])}{chip_estado(estado_ctcp(f))}</a>'
                     f'<a class="nt" href="{E(f.get("url", ""))}" target="_blank" rel="noopener" title="Texto completo en ctcp.gov.co">↗</a></li>')
    return (f'<details class="desp desp-ctcp" data-tipo="ctcp"><summary><span class="desp-et">◇ Conceptos del CTCP que lo citan '
            f'<span class="cuenta">{miles(len(lista))}</span></span></summary><div class="desp-cont">'
            f'<p class="ayuda">Consejo Técnico de la Contaduría Pública · del más reciente al más antiguo · Clic: consulta, respuesta y normativa concordante sin salir de la página · ↗: PDF en ctcp.gov.co</p>'
            f'<ul class="lista-concordia lista-ctcp">{"".join(items)}</ul></div></details>')


def respuesta_pj(p) -> str:
    """Respuesta corta al problema jurídico; con (+) despliega la respuesta desarrollada (tesis)."""
    corta, larga = (p[1] if len(p) > 1 else ""), (p[2] if len(p) > 2 else "")
    if not corta and not larga:
        return ""
    if not larga:
        return f'<p class="pj-r">Respuesta: <b>{E(corta)}</b></p>'
    return (f'<details class="pj-det"><summary class="pj-r">Respuesta: <b>{E(corta or "ver")}</b>'
            f'<span class="pj-mas" aria-hidden="true"></span><span class="sr">Ver la respuesta desarrollada</span></summary>'
            f'<p class="pj-tesis">{E(larga)}</p></details>')


def datos_sentencia(f: dict) -> list:
    """Filas de datos de la sentencia, en el orden de SAMAI."""
    return [("Providencia del", fecha_es(f.get("fecha", ""))), ("Fecha proceso", fecha_es(f.get("fproc", ""))),
            ("Clase del proceso", f.get("clase", "").replace("LEY 1437 ", "").capitalize()),
            ("Sala de decisión", f.get("sala") or "Sección Cuarta"), ("Sentencia", f.get("tipo") or "Sentencia"),
            ("Ponente", f.get("ponente", "")), ("Actor", f.get("actor", "")), ("Demandado", f.get("demandado", "")),
            ("Radicado", rad_fmt(f.get("rad", ""))), ("Número interno", f.get("interno", "")), ("Número de relatoría", f.get("nr", "")),
            ("Salvamentos y aclaraciones", f.get("salvamentos", ""))]


def html_sentencia(sid: str, f: dict, meta) -> str:
    rot = rotulo_sentencia(f)
    tit = titulo_sentencia(f)
    oficial = url_oficial(f)
    chips = "".join(f'<span class="chip-c">{E(x)}</span>' for x in (
        f.get("tipo") if f.get("tipo", "Sentencia") != "Sentencia" else "",
        f.get("clase", "").replace("LEY 1437 ", "").capitalize()) if x) + chip_estado(decision_corta(f.get("decision", "")))
    dato = lambda k, v: f"<dt>{k}</dt><dd>{E(v)}</dd>" if v else ""
    citas = "".join(
        f'<li><a class="ref" data-ref="{x}" href="../{ruta(x)}"><span class="badge badge-{doc_de(x)}">{E(DOCINFO[doc_de(x)]["corto"])} '
        f'{E(etiqueta_art(ARTS[x]))}</span> {E(oracion(sin_notas(ARTS[x]["epigrafe"]))[:110])}</a></li>' for x in CITAJ.get(sid, []))
    probs = "".join(f'<li><p class="pj">{E(p[0])}</p>{respuesta_pj(p)}</li>' for p in f.get("problemas", []))
    titulacion = "".join(x for x in (
        f'<h3 class="c-sub">Descriptores</h3><p class="c-txt">{E(f["descriptores"])}</p>' if f.get("descriptores") else "",
        f'<h3 class="c-sub">Extracto</h3><p class="c-txt">{E(f["extracto"])}{" …" if len(f.get("extracto", "")) >= 2500 else ""}</p>' if f.get("extracto") else "",
        f'<h3 class="c-sub">Sustento normativo</h3><p class="c-txt">{E(f["fuentes"])}</p>' if f.get("fuentes") else "",
        f'<p class="nota-c">{E(f["nota"])}</p>' if f.get("nota") else "") if x)
    texto = TEXTOS.get(f["nr"])
    cuerpo_texto = (texto.read_text(encoding="utf-8") if texto else
                    f'<p class="ayuda">La relatoría no publica en línea el texto de esta sentencia. Puede intentar descargar el original '
                    f'<a href="{E(oficial)}" target="_blank" rel="noopener">desde la relatoría del Consejo de Estado ↗</a>.</p>')
    cuerpo = f"""<article class="articulo concepto sentencia" data-id="{sid}">
  <nav class="miga" aria-label="Ubicación"><a href="../index.html">Inicio</a> <span>›</span> Consejo de Estado <span>›</span> Sección Cuarta</nav>
  <header class="art-cab">
    <p class="art-num"><span class="badge badge-jur">Consejo de Estado</span> {E(rot)} · {E(fecha_es(f.get("fecha", "")))}</p>
    <h1 class="h1-largo">{E(tit)}</h1>
  </header>
  {f'<p class="chips-c">{chips}</p>' if chips else ''}
  <dl class="datos-s">{"".join(dato(k, v) for k, v in datos_sentencia(f))}</dl>
  {f'<h3 class="c-sub">Problemas jurídicos</h3><ol class="lista-pj">{probs}</ol>' if probs else ''}
  {f'<details class="desp desp-jurce"><summary><span class="desp-et">Titulación de la relatoría</span></summary><div class="desp-cont">{titulacion}</div></details>' if titulacion else ''}
  {f'<details class="desp desp-concordia" open><summary><span class="desp-et">Normas que aplica <span class="cuenta">{len(CITAJ.get(sid, []))}</span></span></summary><div class="desp-cont"><ul class="lista-concordia">{citas}</ul></div></details>' if citas else ''}
  <section class="texto-sentencia" aria-label="Texto de la sentencia">
    <h2>Texto de la sentencia</h2>
    {cuerpo_texto}
  </section>
  <p class="c-pie fuente-s">Fuente: relatoría del Consejo de Estado (NR {E(f["nr"])}). Copia del texto publicada para consulta; el documento oficial puede
  <a href="{E(oficial)}" target="_blank" rel="noopener">descargarse de la relatoría ↗</a>.</p>
</article>"""
    desc = f"{rot} del Consejo de Estado, Sección Cuarta ({fecha_es(f.get('fecha', ''))}): {tit}"[:300]
    return pagina(f"{rot} — Consejo de Estado, Sección Cuarta | {MARCA}", desc, cuerpo, "../",
                  f"{BASE_URL}{pagina_sentencia(f)}", "pag-sentencia", meta=meta)


def barra_herramientas(tipos_presentes, url_dian):
    chips = "".join(
        f'<label class="chip chip-{t}"><input type="checkbox" data-filtro="{t}" checked> {E(n)}</label>'
        for t, n in FILTROS if t in tipos_presentes
    )
    return f"""<div class="herramientas">
  <div class="acciones">
    <button type="button" class="btn" data-accion="expandir">Expandir todo</button>
    <button type="button" class="btn" data-accion="contraer">Contraer todo</button>
    <button type="button" class="btn btn-sec" data-accion="copiar">Copiar enlace</button>
    <a class="btn btn-sec" href="{E(url_dian)}" target="_blank" rel="noopener">Ver en normograma DIAN ↗</a>
  </div>
  {f'<div class="filtros" aria-label="Mostrar desplegables">{chips}</div>' if chips else ''}
</div>"""


# ------------------------------------------------------------------ árboles
def contar_arts(n):
    return sum(1 if "art" in h else contar_arts(h) for h in n["hijos"])


def arbol_html(nodos, prefijo):
    out = []
    for n in nodos:
        if "art" in n:
            a = ARTS[n["art"]]
            der = " derogado" if a["derogado"] else ""
            out.append(f'<li class="h-art{der}"><a href="{prefijo}{ruta(a["id"])}"><b>{E(etiqueta_art(a))}</b> '
                       f'{titulo_bonito(oracion(a["epigrafe"]))}</a></li>')
        else:
            out.append(f'<li class="h-enc n{n["nivel"]}" id="{n["id"]}"><details><summary>{titulo_bonito(oracion(n["titulo"]))}'
                       f' <span class="cuenta">{contar_arts(n)}</span></summary><ul>{arbol_html(n["hijos"], prefijo)}</ul></details></li>')
    return "".join(out)


def arbol_json(nodos):
    out = []
    for n in nodos:
        if "art" in n:
            a = ARTS[n["art"]]
            out.append([a["id"], a["numero"], oracion(sin_notas(a["epigrafe"]))[:90], 1 if a["derogado"] else 0])
        else:
            out.append({"i": n["id"], "t": oracion(sin_notas(n["titulo"])), "n": n["nivel"], "h": arbol_json(n["hijos"])})
    return out



# ------------------------------------------------------------------ metadatos de resultados (ubicación, estado, contadores)
ORDINAL = {"PRIMERO": "I", "SEGUNDO": "II", "TERCERO": "III", "CUARTO": "IV", "QUINTO": "V", "SEXTO": "VI",
           "SÉPTIMO": "VII", "SEPTIMO": "VII", "OCTAVO": "VIII", "NOVENO": "IX", "DÉCIMO": "X", "PRELIMINAR": "preliminar"}
LIBRO_ET = {"I": "Renta", "II": "Retención", "III": "IVA", "IV": "Timbre", "V": "Procedimiento", "VI": "GMF",
            "VII": "Normalización", "VIII": "Régimen Simple"}
RE_NIVEL = re.compile(r"^\s*(LIBRO|PARTE|T[ÍI]TULO|CAP[ÍI]TULO|SECCI[ÓO]N)\s+([A-ZÁÉÍÓÚ0-9\-]+)", re.I)
NIVEL = {"LIBRO": "Libro", "PARTE": "Parte", "TITULO": "Título", "TÍTULO": "Título", "CAPITULO": "Cap.", "CAPÍTULO": "Cap.",
         "SECCION": "Secc.", "SECCIÓN": "Secc."}


ESENCIALES = {"240": "Tarifa de renta", "771-2": "Soporte de costos", "647": "Inexactitud", "26": "Depuración de la renta",
              "107": "Deducciones", "420": "Hechos generadores IVA", "714": "Firmeza", "241": "Tarifa personas naturales",
              "476": "Excluidos de IVA", "555-2": "RUT"}
ATAJOS = ["240", "771-2", "647", "107", "714", "420"]
ATAJOS_TEMA = ["beneficio de auditoría", "factura electrónica", "sanción por inexactitud"]


def ubicacion(a, doc) -> str:
    out = []
    for r in a["ruta"]:
        m = RE_NIVEL.match(r["titulo"])
        if not m:
            continue
        nivel, num = m.group(1).upper(), m.group(2).upper().rstrip(".")
        num = ORDINAL.get(num, num)
        etq = f"{NIVEL.get(nivel, nivel.capitalize())} {num}"
        if doc == "et" and nivel == "LIBRO" and num in LIBRO_ET:
            etq += f" ({LIBRO_ET[num]})"
        if num == "preliminar":
            etq = "Título preliminar"
        out.append(etq)
        if len(out) == 2:
            break
    return ", ".join(out)


RE_MOD = re.compile(r"(modificad|adicionad|sustituid|subrogad|derogad|reformad)\w*\s+(?:t[áa]citamente\s+)?por\s+(?:el|los)\s+"
                    r"(?:art[íi]culos?|numeral|literal)[^<>]{0,60}?\s+(?:de\s+la|del)\s+"
                    r"(Ley|Decreto(?:\s+Legislativo|\s+Ley|\s+Extraordinario)?|Resoluci[óo]n(?:\s+DIAN)?)\s+(\d+[A-Z]?)\s+de\s+(\d{4})", re.I)


def modificaciones(a):
    """(número de normas que modificaron el artículo, año de la última) según sus notas de vigencia;
    no cuenta la norma que lo creó (<Artículo adicionado por …>)."""
    cab = a["texto"][:400]
    m0 = re.search(r"<Art[íi]culo adicionado por[^>]*?(\d+[A-Z]?) de (\d{4})", cab)
    origen = (m0.group(1), m0.group(2)) if m0 else None
    normas = {}
    for b in a["bloques"]:
        if b["tipo"] == "seccion" and b["etiqueta"].lower().startswith("notas de vigencia"):
            t = re.sub(r"<[^>]+>", " ", H.unescape(b["html"]))
            for m in RE_MOD.finditer(t):
                k = (m.group(2).split()[0].lower(), m.group(3), m.group(4))
                if origen and (k[1], k[2]) == origen:
                    continue
                normas[k] = int(m.group(4))
    return len(normas), (max(normas.values()) if normas else 0)


def ultima_reforma(a) -> str:
    """Norma más reciente que modificó el artículo según sus notas de vigencia: 'Ley 2277 de 2022'."""
    cab = a["texto"][:400]
    m0 = re.search(r"<Art[íi]culo adicionado por[^>]*?(\d+[A-Z]?) de (\d{4})", cab)
    origen = (m0.group(1), m0.group(2)) if m0 else None
    mejor = None
    for b in a["bloques"]:
        if b["tipo"] == "seccion" and b["etiqueta"].lower().startswith("notas de vigencia"):
            t = re.sub(r"<[^>]+>", " ", H.unescape(b["html"]))
            for m in RE_MOD.finditer(t):
                if origen and (m.group(3), m.group(4)) == origen:
                    continue
                k = (int(m.group(4)), int(re.sub(r"\D", "", m.group(3)) or 0))
                if mejor is None or k > mejor[0]:
                    tipo = re.sub(r"\s+", " ", m.group(2)).strip()
                    tipo = tipo[:1].upper() + tipo[1:].lower()
                    mejor = (k, f"{tipo} {m.group(3)} de {m.group(4)}")
    return mejor[1] if mejor else ""


# sellos curados (hechos históricos que el normograma registra en notas, no en la estructura del artículo)
SELLOS_EXTRA = {"240": [("der", "D. Leg. 1474/2025 · inexequible C-079-26",
                         "Decreto Legislativo 1474 de 2025, art. 6 (15 puntos adicionales al sector financiero en 2026): "
                         "suspendido por el Auto A-084-26 y declarado inexequible por la Sentencia C-079-26")]}


def sellos(a, doc) -> str:
    """Sellos de vigencia del artículo: vigente o derogado y la última norma que lo modificó."""
    if a.get("anexo"):
        return ""
    if a["derogado"]:
        h = '<span class="sello sello-der">Derogado</span>'
    else:
        h = '<span class="sello sello-vig">Vigente</span>'
        ult = ultima_reforma(a)
        if ult:
            h += f'<span class="sello sello-mod">Modificado · {E(ult)}</span>'
    if doc == "et":
        for c, t, tit in SELLOS_EXTRA.get(a["numero"], []):
            h += f'<span class="sello sello-{c}" title="{E(tit)}">{E(t)}</span>'
    return f'<p class="sellos">{h}</p>'


def estado_norma(a, nmod, anio) -> str:
    if a["derogado"]:
        return "Derogado"
    return f"Modificado {anio}" if nmod else "Vigente"


def estado_concepto(nota: str) -> str:
    n = (nota or "").lower()
    if not n or not (n.startswith("<nota de vigencia") or re.search(
            r"(concepto|oficio|presente)\s+(\w+\s+){0,3}(revocad|reconsiderad|modificad|aclarad|adicionad|suspendid)"
            r"|mediante el cual se (aclara|modifica|revoca|reconsidera)", n)):
        return ""
    parc = "parcial" in n
    for k, v in (("revoc", "Revocado"), ("reconsider", "Reconsiderado"), ("suspend", "Suspendido"),
                 ("modific", "Modificado"), ("adicion", "Modificado"), ("aclar", "Aclarado")):
        if k in n:
            return v + (" parcialmente" if parc and v != "Aclarado" and v != "Suspendido" else "")
    return ""


def slug_estado(t: str) -> str:
    return unicodedata.normalize("NFKD", t.split()[0].lower()).encode("ascii", "ignore").decode() if t else ""


def chip_estado(t: str) -> str:
    return f' <span class="est est-{slug_estado(t)}">{E(t)}</span>' if t else ""


def decision_corta(d: str) -> str:
    """Sentido del fallo normalizado; las combinaciones se resumen en la decisión de fondo."""
    partes = [x.strip() for x in (d or "").upper().split("/") if x.strip() not in ("", "NO APLICA", "SV")]
    if not partes:
        return ""
    fondo = [x for x in partes if x != "INHIBITORIO"] or partes
    if len(set(fondo)) > 1:
        return "Accede parcialmente"
    return {"ACCEDE": "Accede", "NIEGA": "Niega", "ACCEDE PARCIALMENTE": "Accede parcialmente",
            "INHIBITORIO": "Inhibitorio"}.get(fondo[0], fondo[0].capitalize())

def texto_busqueda(a) -> str:
    t = a["texto"].replace("\n", " ")
    ep = a["epigrafe"].strip()
    i = t.find(ep[:40]) if ep and ep != "Sin epígrafe" else -1
    if 0 <= i < 60:
        t = t[i + len(ep):].lstrip()
    return t


def plano_html(h: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", H.unescape(h))).strip()


# ------------------------------------------------------------------ main
def main():
    for d, info in DOCINFO.items():
        DOCS[d] = json.loads((RAIZ / "data" / info["json"]).read_text(encoding="utf-8"))
        ANCLAS[d] = DOCS[d]["anclas"]
        for a in DOCS[d]["articulos"]:
            if not a["epigrafe"].strip():
                a["epigrafe"] = "Sin epígrafe"
            ARTS[a["id"]] = a
    REL.update(concordar(DOCS))
    TIPOREL.update(tipos_relacion(DOCS, REL))
    REFS.update(referencias_internas(DOCS))
    for _o, _lst in REFS.items():
        for _x in _lst:
            CITADO.setdefault(_x, []).append(_o)
    _orden = {a["id"]: i for d in DOCS.values() for i, a in enumerate(d["articulos"])}
    for _x in CITADO:
        CITADO[_x].sort(key=lambda y: _orden.get(y, 0))
    cargar_doctrina()
    cargar_jurisprudencia()
    cargar_ctcp()
    meta = DOCS["et"]["meta"]
    cambios = cambios_visibles(json.loads(CAMBIOS.read_text(encoding="utf-8")) if CAMBIOS.exists() else [])
    global INTRO
    if cambios:     # número de novedades de la última actualización (el menú lo muestra si fue hoy)
        x = dict(IDS_BITACORA.get(cambios[0].get("fecha", ""), {}), **cambios[0])
        NOV.update(fecha=x.get("fecha", ""), n=len(x.get("nuevos", [])) + len(x.get("modificados", [])) + len(x.get("eliminados", []))
                   + sum(int(x.get(k) or 0) for k in ("doctrina_nuevos", "jurisprudencia_nuevas", "ctcp_nuevos")))
    INTRO = diseno.intro(f"{miles(len(DOCS['et']['articulos']))} artículos · {miles(len(CONC))} conceptos DIAN · "
                         f"{miles(len(JUR))} sentencias · {miles(len(CTCP))} conceptos del CTCP")

    if SITE.exists():
        for hijo in SITE.iterdir():
            if hijo.name in ("CNAME",):
                continue
            shutil.rmtree(hijo) if hijo.is_dir() else hijo.unlink()
    for sub in ["assets", "data"] + [DOCINFO[d]["dir"] for d in DOCINFO] + ([f"api/{d}" for d in DOCINFO] if CON_API else []):
        (SITE / sub).mkdir(parents=True, exist_ok=True)
    (SITE / ".nojekyll").write_text("")
    host = re.sub(r"^https?://", "", BASE_URL).split("/")[0]
    if host and not host.endswith("github.io"):
        (SITE / "CNAME").write_text(host + "\n")  # dominio propio para GitHub Pages
    graf = set()
    origen_graf = RAIZ / "data" / "graficas"
    if origen_graf.exists() and any(origen_graf.iterdir()):
        shutil.copytree(origen_graf, SITE / "graficas", dirs_exist_ok=True)
        graf = {p.name for p in origen_graf.iterdir()}
    for f in ("estilos.css", "app.js", "cuenta.js", "supabase.js", "mtc.js"):
        if (PLANTILLAS / f).exists():
            shutil.copy(PLANTILLAS / f, SITE / "assets" / f)
    for sub in ("fonts", "fuentes"):     # tipografías propias y logos de las fuentes oficiales
        if (PLANTILLAS / sub).exists():
            shutil.copytree(PLANTILLAS / sub, SITE / "assets" / sub, dirs_exist_ok=True)
    paginas_cuenta()
    pagina_terminos()

    # ---- páginas de artículos (todas las normas)
    for doc, info in DOCINFO.items():
        A = DOCS[doc]["articulos"]
        for i, a in enumerate(A):
            prev_a = A[i - 1] if i > 0 else None
            next_a = A[i + 1] if i + 1 < len(A) else None
            miga = " <span>›</span> ".join(
                f'<a href="../index.html#{r["id"]}">{E(oracion(sin_notas(r["titulo"])))}</a>' for r in a["ruta"])
            tipos = {clasificar(b["etiqueta"]) for b in a["bloques"] if b["tipo"] == "seccion"}
            conc = bloque_concordia(a, "../")
            if conc:
                tipos.add("concordia")
            bdoc = bloque_doctrina(a, "../")
            if bdoc:
                tipos.add("doctrinadian")
                conc += bdoc
            bjur = bloque_jurisprudencia(a)
            if bjur:
                tipos.add("jurce")
                conc += bjur
            bct = bloque_ctcp(a)
            if bct:
                tipos.add("ctcp")
                conc += bct
            url_dian = f'{BASE_DOCS}{info["archivo"]}.htm#{a["ancla_dian"]}'
            estado = '<span class="etiqueta-estado derogado">Derogado</span>' if a["derogado"] else ""
            nav = '<nav class="paginacion">'
            nav += (f'<a class="ant" href="{archivo(prev_a["id"])}.html">← {E(etiqueta_art(prev_a))}<small>{E(oracion(prev_a["epigrafe"])[:70])}</small></a>'
                    if prev_a else "<span></span>")
            nav += (f'<a class="sig" href="{archivo(next_a["id"])}.html">{E(etiqueta_art(next_a))} →<small>{E(oracion(next_a["epigrafe"])[:70])}</small></a>'
                    if next_a else "<span></span>")
            nav += "</nav>"
            cuerpo = f"""<article class="articulo con-aside" data-id="{a['id']}">
  <nav class="miga" aria-label="Ubicación"><a href="../index.html{'' if doc == 'et' else '#' + doc}">{E(info['nombre'])}</a>{' <span>›</span> ' + miga if miga else ''}</nav>
  <header class="art-cab">
    <p class="art-num"><span class="badge badge-{doc}">{E(info['corto'])}</span> {E(a['numero'] if a.get('anexo') else 'Artículo ' + a['numero'])} {estado}</p>
    <h1{' class="h1-largo"' if len(a['epigrafe']) > 95 else ''}>{titulo_bonito(oracion(a['epigrafe']).rstrip('.'))}</h1>
    {sellos(a, doc)}
  </header>
  {diseno.panel_recorrido_240() if doc == "et" and a["numero"] == "240" else ""}
  {panel_cifras(a, "../")}
  {barra_herramientas(tipos, url_dian)}
  {conc}
  <div class="cuerpo-norma" id="texto-vigente">
{render_bloques(a['bloques'], '../', graf, doc)}
  </div>
  {nav}
</article>"""
            nombre_doc = info["nombre"]
            rotulo = a["numero"] if a.get("anexo") else f"Artículo {a['numero']}"
            desc = f"{rotulo} — {nombre_doc}: {a['epigrafe']} " + texto_busqueda(a)[:150]
            ld = {"@context": "https://schema.org", "@type": "Legislation", "name": f"{nombre_doc}, {rotulo.lower()}",
                  "legislationIdentifier": f"{info['largo']}, {rotulo.lower()}", "legislationJurisdiction": "CO", "isBasedOn": url_dian}
            html = pagina(
                f"{rotulo} {nombre_doc} — {sin_notas(oracion(a['epigrafe'])).rstrip('.')} | {MARCA}",
                desc[:300], cuerpo, "../", f"{BASE_URL}{ruta(a['id'])}", "pag-articulo", doc=doc, meta=meta,
                extra_head=f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>')
            (SITE / ruta(a["id"])).write_text(html, encoding="utf-8")

            api = {
                "id": a["id"], "documento": info["largo"], "numero": a["numero"], "epigrafe": a["epigrafe"],
                "derogado": a["derogado"], "ruta": [r["titulo"] for r in a["ruta"]], "url": f"{BASE_URL}{ruta(a['id'])}",
                "fuente": url_dian, "texto": a["texto"],
                "concordancias": {DOCINFO[o]["largo"]: [{"id": x, "numero": ARTS[x]["numero"], "epigrafe": ARTS[x]["epigrafe"]}
                                                        for x in lst] for o, lst in REL.get(a["id"], {}).items()},
                "doctrina_dian": [{"id": c, "rotulo": CONC[c].get("rotulo"), "tema": tema_limpio(CONC[c].get("tema", "")),
                                   "url": url_concepto(c)} for c in DOCT.get(a["id"], [])],
                "jurisprudencia_consejo_estado": [{"id": x, "rotulo": rotulo_sentencia(JUR[x]), "fecha": JUR[x].get("fecha"),
                                                   "radicado": rad_fmt(JUR[x].get("rad", "")), "url": BASE_URL + pagina_sentencia(JUR[x]) if JUR[x].get("nr") else url_oficial(JUR[x])}
                                                  for x in JURA.get(a["id"], [])],
                "conceptos_ctcp": [{"id": x, "rotulo": rotulo_ctcp(CTCP[x]), "fecha": CTCP[x].get("fecha"), "tema": CTCP[x].get("tema"),
                                    "url": CTCP[x].get("url")} for x in CTCPA.get(a["id"], [])],
                "desplegables": [{"tipo": clasificar(b["etiqueta"]), "etiqueta": b["etiqueta"],
                                  "texto": re.sub(r"\s+\n", "\n", re.sub(r"<[^>]+>", "", H.unescape(b["html"].replace("</p>", "\n"))).strip())}
                                 for b in a["bloques"] if b["tipo"] == "seccion"],
            }
            if CON_API:
                (SITE / "api" / doc / f"{archivo(a['id'])}.json").write_text(json.dumps(api, ensure_ascii=False), encoding="utf-8")

        # índices JSON por documento
        (SITE / "data" / f"arbol-{doc}.json").write_text(
            json.dumps(arbol_json(DOCS[doc]["arbol"]), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        busq = []
        for a in A:
            nmod, anio = modificaciones(a)
            ncon = sum(len(l) for l in REL.get(a["id"], {}).values())
            MODS[a["id"]] = nmod
            busq.append([a["id"], a["numero"], oracion(a["epigrafe"]), texto_busqueda(a), 1 if a["derogado"] else 0,
                         ubicacion(a, doc), estado_norma(a, nmod, anio), [ncon, len(DOCT.get(a["id"], [])), len(JURA.get(a["id"], [])), nmod, len(CTCPA.get(a["id"], []))]])
        (SITE / "data" / f"busqueda-{doc}.json").write_text(json.dumps(busq, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        anot = [[a["id"], " ".join(f"[{b['etiqueta']}] " + plano_html(b["html"]) for b in a["bloques"]
                                   if b["tipo"] == "seccion" and clasificar(b["etiqueta"]) != "anterior")] for a in A]
        (SITE / "data" / f"anotaciones-{doc}.json").write_text(json.dumps(anot, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---- doctrina DIAN: índices de búsqueda y fichas por año
    if CONC:
        (SITE / "data" / "doctrina").mkdir(parents=True, exist_ok=True)
        orden = sorted(CONC, key=lambda c: (-CONC[c].get("anio", 0), c))
        busq = [[c, CONC[c].get("rotulo", ""), tema_limpio(CONC[c].get("tema", "")),
                 " ".join(x for x in (CONC[c].get("descriptores", ""), CONC[c].get("banco", ""), CONC[c].get("clasificacion", ""),
                                      " ".join(CONC[c].get("categorias", []))) if x), 0,
                 (CONC[c].get("categorias") or [""])[0], estado_concepto(CONC[c].get("nota", "")), [len(CITA.get(c, []))]] for c in orden]
        (SITE / "data" / "busqueda-doc.json").write_text(json.dumps(busq, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        anot = [[c, " ".join(x for x in (CONC[c].get("problema", ""), CONC[c].get("tesis", ""), CONC[c].get("fuentes", "")) if x)]
                for c in orden]
        (SITE / "data" / "anotaciones-doc.json").write_text(json.dumps(anot, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        por_anio = {}
        for c in orden:
            k = CONC[c]
            por_anio.setdefault(k.get("anio", 0), {})[c] = {
                "r": k.get("rotulo", ""), "t": tema_limpio(k.get("tema", "")), "f": k.get("fecha", ""), "b": k.get("banco", ""),
                "p": k.get("problema", ""), "te": k.get("tesis", ""), "d": k.get("descriptores", ""), "fu": k.get("fuentes", ""),
                "x": k.get("extracto", ""), "n": k.get("nota", ""), "cat": k.get("categorias", []), "cl": k.get("clasificacion", ""),
                "e": estado_concepto(k.get("nota", "")),
                "c": [[x, etiqueta_art(ARTS[x]), oracion(sin_notas(ARTS[x]["epigrafe"]))[:90]] for x in CITA.get(c, [])],
            }
        for anio, dd in por_anio.items():
            (SITE / "data" / "doctrina" / f"{anio}.json").write_text(json.dumps(dd, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---- jurisprudencia Consejo de Estado: índices de búsqueda y fichas por año
    if JUR:
        (SITE / "data" / "jurisprudencia").mkdir(parents=True, exist_ok=True)
        orden = sorted(JUR, key=lambda x: (JUR[x].get("fecha", ""), x), reverse=True)
        busq, anot_j, por_anio = [], [], {}
        for sid in orden:
            f = JUR[sid]
            busq.append([sid, rotulo_sentencia(f), titulo_sentencia(f)[:300],
                         " ".join(x for x in (re.sub(r"^MEDIO DE CONTROL DE NULIDAD Y RESTABLECIMIENTO DEL DERECHO / ", "", f.get("descriptores", ""))[:280], f.get("ponente", ""), f.get("actor", ""), f.get("demandado", ""),
                                              f.get("decision", ""), f.get("rad", ""), rad_fmt(f.get("rad", "")), f.get("nr", "")) if x), 0,
                         "C.P. " + " ".join(w.capitalize() for w in f.get("ponente", "").split()[:3]) if f.get("ponente") else "",
                         decision_corta(f.get("decision", "")), [len(CITAJ.get(sid, []))]])
            anot_j.append([sid, " ".join(x for x in (" ".join(p[0] for p in f.get("problemas", [])), f.get("extracto", "")[:1200], f.get("fuentes", "")[:400]) if x)])
            por_anio.setdefault(f.get("fecha", "")[:4] or "0", {})[sid] = {
                "r": rotulo_sentencia(f), "t": titulo_sentencia(f), "f": fecha_es(f.get("fecha", "")), "po": f.get("ponente", ""),
                "ac": f.get("actor", ""), "de": f.get("demandado", ""), "cl": f.get("clase", "").replace("LEY 1437 ", "").capitalize(),
                "ti": f.get("tipo", ""), "dc": (f.get("decision", "") or "").capitalize(), "e": decision_corta(f.get("decision", "")), "sv": f.get("salvamentos", ""),
                "ra": rad_fmt(f.get("rad", "")), "ni": f.get("interno", ""), "d": f.get("descriptores", ""),
                "pr": [[p[0], p[1] if len(p) > 1 else "", (p[2] if len(p) > 2 else "")[:1800]] for p in f.get("problemas", [])],
                "fq": fecha_es(f.get("fproc", "")), "sa": f.get("sala") or "Sección Cuarta",
                # el extracto se omite cuando cada problema ya trae su respuesta desarrollada
                "x": "" if f.get("problemas") and all(len(p) > 2 and p[2] for p in f["problemas"]) else f.get("extracto", ""), "fu": f.get("fuentes", ""), "n": f.get("nota", ""),
                "u": pagina_sentencia(f), "uo": url_oficial(f) if f.get("nr") else "", "us": url_samai(f["rad"]) if f.get("fuente") == "samai" else "",
                "c": [[x, etiqueta_art(ARTS[x]), oracion(sin_notas(ARTS[x]["epigrafe"]))[:90]] for x in CITAJ.get(sid, [])],
            }
        (SITE / "data" / "busqueda-jur.json").write_text(json.dumps(busq, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (SITE / "data" / "anotaciones-jur.json").write_text(json.dumps(anot_j, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        for anio, dd in por_anio.items():
            (SITE / "data" / "jurisprudencia" / f"{anio}.json").write_text(json.dumps(dd, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---- conceptos del CTCP: índices de búsqueda y fichas por año
    if CTCP:
        (SITE / "data" / "ctcp").mkdir(parents=True, exist_ok=True)
        orden = sorted(CTCP, key=lambda x: (CTCP[x].get("fecha", ""), x), reverse=True)
        busq, anot_t, por_anio = [], [], {}
        for tid in orden:
            f = CTCP[tid]
            po = " ".join(w.capitalize() for w in (f.get("ponente") or "").split()[:3])
            busq.append([tid, rotulo_ctcp(f), oracion(f.get("tema", ""))[:300],
                         " ".join(x for x in ((f.get("resumen") or f.get("respuesta", ""))[:600], f"Radicación {f['anio']}-{f['num']}.",
                                              f.get("ponente", ""), " ".join(f.get("otras", []))) if x), 0,
                         ("C.P. " + po) if po else "", estado_ctcp(f), [len(CITAT.get(tid, []))]])
            anot_t.append([tid, " ".join(x for x in (f.get("consulta", ""), f.get("respuesta", "")) if x)])
            por_anio.setdefault(str(f["anio"]), {})[tid] = {
                "r": rotulo_ctcp(f), "t": oracion(f.get("tema", "")), "f": fecha_es(f.get("fecha", "")), "rad": f["num"] if f.get("tipo") else f"{f['anio']}-{f['num']}", "ti": f.get("tipo", ""),
                "rs": f.get("resumen", ""), "cs": f.get("consulta", ""), "x": f.get("respuesta", ""), "po": f.get("ponente", ""),
                "o": f.get("otras", []), "e": estado_ctcp(f), "u": f.get("url", ""),
                "c": [[x, etiqueta_art(ARTS[x]), oracion(sin_notas(ARTS[x]["epigrafe"]))[:90]] for x in CITAT.get(tid, [])],
            }
        (SITE / "data" / "busqueda-ctcp.json").write_text(json.dumps(busq, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (SITE / "data" / "anotaciones-ctcp.json").write_text(json.dumps(anot_t, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        for anio, dd in por_anio.items():
            (SITE / "data" / "ctcp" / f"{anio}.json").write_text(json.dumps(dd, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    if CON_API:
        (SITE / "api" / "indice.json").write_text(json.dumps({
            "meta": {"corte_normograma": meta["corte_normograma"], "documentos": {d: DOCINFO[d]["largo"] for d in DOCINFO}},
            "articulos": [{"id": a["id"], "documento": doc_de(a["id"]), "numero": a["numero"], "epigrafe": a["epigrafe"],
                           "derogado": a["derogado"], "ruta": [r["titulo"] for r in a["ruta"]], "api": f"api/{doc_de(a['id'])}/{archivo(a['id'])}.json"}
                          for d in DOCINFO for a in DOCS[d]["articulos"]],
            "concordancias": REL,
        }, ensure_ascii=False), encoding="utf-8")

    # ---- portada
    n_rel = sum(len(l) for k, v in REL.items() if doc_de(k) == "et" for l in v.values()) + \
        sum(len(l) for k, v in REL.items() if doc_de(k) != "et" for o, l in v.items() if o != "et") // 2
    radios = "".join(f'<label><input type="radio" name="fuente" value="{d}"> {E(DOCINFO[d]["corto"] if d != "et" else "Estatuto")}</label>' for d in DOCINFO)
    if CONC:
        radios += '<label><input type="radio" name="fuente" value="doc"> Doctrina DIAN</label>'
    if JUR:
        radios += '<label><input type="radio" name="fuente" value="jur"> Consejo de Estado</label>'
    if CTCP:
        radios += '<label><input type="radio" name="fuente" value="ctcp"> CTCP</label>'
    cifras = "".join(f'<li><b>{miles(len(DOCS[d]["articulos"]))}</b><span>{"artículos del ET" if d == "et" else "artículos y anexos " + ("del " if d == "dur" else "de la ") + E(DOCINFO[d]["corto"])}</span></li>' for d in DOCINFO)
    pestanas = "".join(
        f'<button type="button" role="tab" class="pestana{" activa" if d == "et" else ""}" data-tab="{d}" aria-selected="{"true" if d == "et" else "false"}">'
        f'{E(DOCINFO[d]["nombre"])} <span class="cuenta">{miles(len(DOCS[d]["articulos"]))}</span></button>' for d in DOCINFO)
    extras = {"et": '<a class="btn btn-sec" href="preliminar.html">Advertencia</a><a class="btn btn-sec" href="disposiciones-finales.html">Disposiciones finales</a>'}
    indices = "".join(
        f'<div class="indice-doc" data-doc="{d}"{"" if d == "et" else " hidden"}><div class="indice-cab"><h2>Índice {"del " + E(DOCINFO[d]["nombre"]) if d != "r227" else "de la " + E(DOCINFO[d]["nombre"])}</h2>'
        f'<div class="acciones"><button type="button" class="btn btn-sec" data-accion="expandir-indice">Expandir todo</button>'
        f'{extras.get(d, f"<a class=\"btn btn-sec\" href=\"{DOCINFO[d]["pre"]}\">Encabezado y considerandos</a>")}</div></div>'
        f'<div class="filtro-portada"><input type="search" class="filtro-indice" data-arbol=".indice-doc[data-doc={d}] .arbol-portada" '
        f'placeholder="Buscar en el índice {"del Estatuto" if d == "et" else "del DUR 1625" if d == "dur" else "de la Resolución 227"}: número de artículo o tema (ej. 240, dividendos, factura electrónica)" '
        f'aria-label="Buscar en el índice" autocomplete="off"><p class="filtro-cuenta" aria-live="polite"></p></div>'
        f'<ul class="arbol-portada">{arbol_html(DOCS[d]["arbol"], "")}</ul></div>' for d in DOCINFO)
    # ---- sugerencias antes de escribir: más citados, más modificados y esenciales (solo Estatuto)
    por_num = {a["numero"]: a for a in DOCS["et"]["articulos"]}
    def item_dest(a, extra):
        return [a["id"], a["numero"], oracion(sin_notas(a["epigrafe"])).rstrip(".")[:80], extra]
    def cuenta_txt(a):
        nd, nj = len(DOCT.get(a["id"], [])), len(JURA.get(a["id"], []))
        return " · ".join(x for x in (f"{miles(nd)} conceptos" if nd else "", f"{miles(nj)} sentencias" if nj else "") if x)
    vivos = [a for a in DOCS["et"]["articulos"] if not a["derogado"]]
    citados = sorted(vivos, key=lambda a: -(len(DOCT.get(a["id"], [])) + len(JURA.get(a["id"], []))))[:6]
    modif = sorted(vivos, key=lambda a: (-MODS.get(a["id"], 0), a["numero"]))[:6]
    esenciales = [por_num[n] for n in ESENCIALES if n in por_num][:6]
    destacados = {
        "cit": [item_dest(a, cuenta_txt(a)) for a in citados],
        "mod": [item_dest(a, f"{MODS[a['id']]} reformas") for a in modif],
        "ese": [item_dest(a, ESENCIALES[a["numero"]]) for a in esenciales],
    }
    atajos = "".join(f'<a class="atajo" href="{ruta(por_num[n]["id"])}">Art. {E(n)}</a>' for n in ATAJOS if n in por_num) + \
        "".join(f'<button type="button" class="atajo atajo-tema" data-q="{E(t)}">{E(t)}</button>' for t in ATAJOS_TEMA)
    # ---- Marco Técnico Contable (Ley 1314, DUR 2420, NIIF, Pymes, microempresas, NIA y conceptos del CTCP)
    MTC = None
    if (RAIZ / "data" / "mtc" / "catalogo.json").exists():
        try:
            import mtc_sitio
            MTC = mtc_sitio.Sitio(SITE, pagina, BASE_URL, meta, miles)
        except Exception as e:  # noqa: BLE001 - el marco técnico nunca debe impedir publicar el Estatuto
            print(f"MTC: no se pudo preparar ({e})")
    seccion_mtc = MTC.seccion_portada() if MTC else ""
    buscador = f"""<form id="form-busqueda" class="busqueda-grande" role="search" onsubmit="return false" autocomplete="off">
    <div class="caja-busqueda">
      <input id="q" type="search" placeholder="Artículo, concepto o tema: 240, beneficio de auditoría, concepto 18702…" autocomplete="off" aria-label="Buscar en el Estatuto Tributario, el Decreto 1625 y la Resolución 227" aria-autocomplete="list" aria-controls="sugerencias-q">
    </div>
    <nav class="atajos" aria-label="Accesos rápidos">{atajos}</nav>
    <div class="opciones-busqueda">
      <div class="segmentos" role="radiogroup" aria-label="Buscar en">
        <label><input type="radio" name="fuente" value="todo" checked> Todo</label>{radios}
      </div>
      <label class="chk"><input type="checkbox" id="en-anotaciones"> Incluir notas, concordancias, doctrina y jurisprudencia</label>
      <label class="chk"><input type="checkbox" id="sin-derogados"> Excluir derogados</label>
    </div>
  </form>"""
    # ---- cifras de la portada: se recalculan en cada corrida con los datos sincronizados
    r227 = diseno.res227_partes(DOCS["r227"]["articulos"])
    dur_arts = sum(1 for a in DOCS["dur"]["articulos"] if not a.get("anexo"))
    dur_anx = len(DOCS["dur"]["articulos"]) - dur_arts
    n_mtc = 0
    for f in (RAIZ / "data" / "mtc" / "conceptos").glob("*.json") if (RAIZ / "data" / "mtc" / "conceptos").exists() else []:
        try:
            n_mtc += len(json.loads(f.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001
            pass
    def plural(n, uno, varios):
        return f"{miles(n)} {uno if n == 1 else varios}"
    cifras_p = [
        (len(DOCS["et"]["articulos"]), "artículos del Estatuto Tributario", ""),
        (dur_arts, "artículos del DUR 1625 de 2016", f"y {plural(dur_anx, 'anexo', 'anexos')}" if dur_anx else ""),
        (r227["articulos"], "artículos de la Resolución 227 de 2025",
         " · ".join(x for x in ((f"{miles(r227['original'])} del texto original y {miles(r227['adicionados'])} adicionados" if r227["adicionados"] else ""),
                                plural(r227["anexos"], "anexo", "anexos") if r227["anexos"] else "") if x)),
        (n_rel, "concordancias entre normas", ""),
        (len(CONC), "conceptos y oficios de la DIAN", ""),
        (len(JUR), "sentencias del Consejo de Estado", ""),
        (len(CTCP), "conceptos del CTCP concordados con el Estatuto", ""),
        (n_mtc, "conceptos y orientaciones del CTCP en el Marco Técnico Contable", ""),
    ]
    # ---- artículo de muestra (240): hoja del códice y vista de la aplicación con sus datos reales
    a240 = por_num.get("240") or DOCS["et"]["articulos"][0]
    aid = a240["id"]
    lista_et = DOCS["et"]["articulos"]
    k240 = next(i for i, x in enumerate(lista_et) if x["id"] == aid)
    vecinos = [(x["numero"], oracion(sin_notas(x["epigrafe"])).rstrip(".")[:34], ruta(x["id"])) for x in lista_et[max(0, k240 - 1):k240 + 6]]
    texto240 = sin_notas(re.sub(r"^ART[ÍI]CULO\s+[\w-]+\.\s*[^.]*\.\s*", "", a240["texto"].split("\n")[0]))
    def top_doc(ids, n):
        ids = sorted(ids, key=lambda c: (CONC[c].get("anio", 0), c), reverse=True)[:n]
        return [(CONC[c].get("rotulo", c), tema_limpio(CONC[c].get("tema", ""))[:90]) for c in ids]
    def top_ctcp(ids, n):
        ids = sorted(ids, key=lambda t: CTCP[t].get("fecha", ""), reverse=True)[:n]
        return [(rotulo_ctcp(CTCP[t]), oracion(CTCP[t].get("tema", ""))[:90]) for t in ids]
    nmod240, _anio240 = modificaciones(a240)
    ctx = {
        "destacados": json.dumps(destacados, ensure_ascii=False), "buscador": buscador,
        "actualizado": re.sub(r" de \d{4} · ", ", ", fecha_bitacora(datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=-5))).strftime("%Y-%m-%d %H:%M"))),
        "corte": meta["corte_normograma"].split(" (")[0],
        "art": {"numero": a240["numero"], "epigrafe": oracion(sin_notas(a240["epigrafe"])).rstrip("."), "inciso": texto240,
                "sellos": sellos(a240, "et"), "ruta": ruta(aid), "ubic": "Libro I · Tarifas", "capitulo": "Cap. IX · Tarifas", "nmod": nmod240},
        "cuentas": [(len(REL.get(aid, {}).get("dur", [])), "artículos del DUR 1625", ""), (len(DOCT.get(aid, [])), "conceptos y oficios DIAN", ""),
                    (len(JURA.get(aid, [])), "sentencias del Consejo de Estado", ""), (len(CTCPA.get(aid, [])), "conceptos del CTCP", "")],
        "vecinos": vecinos,
        "rail": [("Doctrina DIAN", len(DOCT.get(aid, [])), top_doc(DOCT.get(aid, []), 2)),
                 ("DUR 1625 de 2016", len(REL.get(aid, {}).get("dur", [])), []),
                 ("Consejo de Estado", len(JURA.get(aid, [])), []),
                 ("Conceptos del CTCP", len(CTCPA.get(aid, [])), top_ctcp(CTCPA.get(aid, []), 1))],
        "cifras": cifras_p, "n_doc": len(CONC), "n_jur": len(JUR),
        "bitacora": [(fecha_bitacora(c.get("fecha", "")), (lambda f: f[:1].upper() + f[1:])(frase_bitacora(c)),
                      __import__("diferencias").slug_fecha(c.get("fecha", "0000-00-00 00:00"))) for c in cambios[:3]],
        "cuenta": CUENTA_ACTIVA, "tg": TG_URL, "pestanas": pestanas, "indices": indices, "mtc": seccion_mtc,
    }
    portada = diseno.portada(ctx)
    (SITE / "index.html").write_text(pagina(
        f"Estatuto Tributario concordado con el DUR 1625 y la Resolución DIAN 227 | {MARCA}",
        "Estatuto Tributario de Colombia, Decreto 1625 de 2016 y Resolución Única DIAN 227 de 2025 concordados: texto vigente, notas de vigencia, concordancias, doctrina DIAN y jurisprudencia, con búsqueda en vivo y actualización automática desde el normograma DIAN.",
        portada, "", BASE_URL, "pag-portada", meta=meta,
        extra_head='<script src="assets/mtc.js" defer></script>' if MTC else ""), encoding="utf-8")
    paginas_mtc = []
    if MTC:
        try:
            n_mtc = MTC.todo()
            paginas_mtc = sorted(str(x.relative_to(SITE)).replace("\\", "/") for x in (SITE / "mtc").rglob("*.html"))
            print(f"MTC: {n_mtc} normas, {len(paginas_mtc)} páginas del marco técnico contable")
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print(f"MTC: error al construir ({e})")

    # ---- páginas auxiliares
    def pag_aux(doc, bloques, extra_html, titulo_h1, archivo, titulo, desc):
        tipos = {clasificar(b["etiqueta"]) for b in bloques if b["tipo"] == "seccion"}
        cuerpo = f"""<article class="articulo"><header class="art-cab"><p class="art-num"><span class="badge badge-{doc}">{DOCINFO[doc]['corto']}</span> {E(DOCINFO[doc]['nombre'])}</p><h1>{E(titulo_h1)}</h1></header>
{barra_herramientas(tipos, BASE_DOCS + DOCINFO[doc]['archivo'] + '.htm')}
<div class="cuerpo-norma">{render_bloques(bloques, '', graf, doc)}{extra_html}</div></article>"""
        (SITE / archivo).write_text(pagina(titulo, desc, cuerpo, "", BASE_URL + archivo, doc=doc, meta=meta), encoding="utf-8")

    pagina_advertencia(meta)
    notas_et = f'<div class="texto-norma notas-pie">{resolver(DOCS["et"]["notas_pie"], "", graf, "et")}</div>'
    pag_aux("et", DOCS["et"]["final"], notas_et, "Disposiciones finales y notas", "disposiciones-finales.html",
            f"Estatuto Tributario — disposiciones finales | {MARCA}", "Artículos segundo a cuarto del Decreto 624 de 1989 y notas de pie de página.")
    for d in DOCINFO:
        if d == "et":
            continue
        notas = f'<div class="texto-norma notas-pie">{resolver(DOCS[d]["notas_pie"], "", graf, d)}</div>' if DOCS[d]["notas_pie"] else ""
        pag_aux(d, DOCS[d]["preliminar"] + DOCS[d]["final"], notas, "Encabezado, considerandos y notas", DOCINFO[d]["pre"],
                f"{DOCINFO[d]['nombre']} — encabezado | {MARCA}", f"Encabezado, considerandos y resumen de notas de vigencia de {DOCINFO[d]['con_articulo']}.")

    items = [bitacora_entrada(c, abierta=(n == 0)) for n, c in enumerate(cambios)]
    if DETALLE:
        (SITE / "data" / "cambios").mkdir(parents=True, exist_ok=True)
        for k, v in DETALLE.items():
            (SITE / "data" / "cambios" / f"{k}.json").write_text(json.dumps(detalle_enlazado(v), ensure_ascii=False, separators=(",", ":")),
                                                               encoding="utf-8")
    suscr = ""
    if CUENTA_ACTIVA or TG_URL:
        suscr = ('<aside class="suscr"><p class="suscr-t">Sabrá qué cambió antes que nadie</p><p>Un correo al día como máximo, solo cuando hay cambios.</p>'
                 + ('<button type="button" class="btn btn-prim btn-correo" data-abrir-cuenta data-boletin>Recibir las novedades por correo</button>' if CUENTA_ACTIVA else '')
                 + (f'<a class="btn btn-tg" href="{E(TG_URL)}" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z"/></svg>Unirme al canal de Telegram</a>' if TG_URL else '')
                 + '</aside>')
    nov = f"""<article class="articulo bitacora"><div class="bit-cab"><header class="art-cab"><p class="art-num">Al día, todos los días</p><h1>Bitácora de novedades</h1>
<p class="bajada">Cada vez que el normograma DIAN publica una nueva versión del Estatuto, del Decreto 1625 o de la Resolución 227, o llegan conceptos y sentencias nuevos, el sitio se regenera y aquí queda el registro, con enlace a cada fuente. Pulse <b>+</b> para ver el detalle de cada actualización.{TG_NOV}</p>
<p class="fecha-act"><span class="punto" aria-hidden="true"></span>Sincronización dos veces al día: 6:23 a. m. y 6:23 p. m.</p></header>{suscr}</div>
{''.join(items) or '<p>Aún no se han detectado cambios desde la publicación inicial.</p>'}</article>
<script>{BITACORA_JS}</script>"""
    (SITE / "novedades.html").write_text(pagina(f"Novedades | {MARCA}", "Registro de artículos del Estatuto Tributario, el DUR 1625 y la Resolución 227 modificados según el normograma DIAN.",
                                                nov, "", BASE_URL + "novedades.html", meta=meta), encoding="utf-8")

    # ---- páginas de sentencias (relatoría tradicional): ficha + texto completo
    paginas_s = []
    if JUR:
        (SITE / "sentencias").mkdir(parents=True, exist_ok=True)
        for sid, f in JUR.items():
            if not f.get("nr"):
                continue
            (SITE / pagina_sentencia(f)).write_text(html_sentencia(sid, f, meta), encoding="utf-8")
            paginas_s.append(pagina_sentencia(f))

    # ---- sitemap / robots
    hoy = datetime.now(timezone.utc).date().isoformat()
    urls = [BASE_URL, BASE_URL + "terminos.html"] + [f"{BASE_URL}{ruta(i)}" for i in ARTS] + [BASE_URL + x for x in paginas_s] + [BASE_URL + x for x in paginas_mtc]
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                      + "".join(f"<url><loc>{u}</loc><lastmod>{hoy}</lastmod></url>" for u in urls) + "</urlset>", encoding="utf-8")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}sitemap.xml\n")
    print(f"Sitio generado en {SITE}: " + ", ".join(f"{len(DOCS[d]['articulos'])} {DOCINFO[d]['corto']}" for d in DOCINFO) + f", {n_rel} concordancias")


if __name__ == "__main__":
    main()
