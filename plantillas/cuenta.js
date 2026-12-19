/* Registro gratuito — Estatuto Tributario · Tribudata.co
   - Cuenta el tiempo de uso real (pestaña visible) en todas las páginas del sitio.
   - Cada 2 minutos de uso propone registrarse; los 4 primeros avisos se pueden cerrar
     y el 5.º ya es obligatorio. El registro es gratuito.
   - Ingreso sin contraseñas: Google o un código de un solo uso enviado al correo (funciona
     también cuando la herramienta está incrustada en Google Sites).
   - Cuentas y perfiles en Supabase (Auth + Postgres con seguridad por filas). La biblioteca
     (assets/supabase.js) solo se descarga cuando hace falta.
   - Configuración en data/cuenta.json (la publica construir_sitio.py en window.ETC_CUENTA_CFG).
     Sin URL ni clave de Supabase el registro queda apagado y el sitio funciona como siempre.
   - Modo demostración (sin servidor) para probar el flujo: código 123456. */
(function () {
  "use strict";
  var CFG = window.ETC_CUENTA_CFG || {};
  var ls = function (k, v) {
    try {
      if (v === undefined) return localStorage.getItem(k);
      if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v);
    } catch (e) { return null; }
  };
  var DEMO = !!CFG.demo || ls("etc_demo_registro") === "1";
  var REAL = !!(CFG.supabase_url && CFG.supabase_clave_publica);
  if (!REAL && !DEMO) return;
  if (REAL && ls("etc_demo_registro") !== "1") DEMO = false;

  var body = document.body;
  var PREF = body.getAttribute("data-prefijo") || "";
  var PERIODO = Number(ls("etc_aviso_seg")) || (Number(CFG.minutos_entre_avisos) || 2) * 60;
  var OBLIG = Number(CFG.aviso_obligatorio) || 5;
  var EMBEBIDO = (function () { try { return window.top !== window.self; } catch (e) { return true; } })();
  var PERFILES = ["Contador público", "Abogado", "Asesor o consultor tributario", "Estudiante", "Docente",
    "Funcionario público", "Empresario o emprendedor", "Otro"];

  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var num = function (k) { return Number(ls(k)) || 0; };
  var leerCuenta = function () { try { return JSON.parse(ls("etc_cuenta") || "null"); } catch (e) { return null; } };
  var cuenta = leerCuenta();
  var abierto = false, obligatorio = false;

  /* ---------------------------------------------------------------- servicio */
  var api = DEMO ? apiDemo() : apiSupabase();

  function apiDemo() {
    var sesion = function () { try { return JSON.parse(ls("etc_demo_sesion") || "null"); } catch (e) { return null; } };
    var perfiles = function () { try { return JSON.parse(ls("etc_demo_perfiles") || "{}"); } catch (e) { return {}; } };
    var entrar = function (correo, metodo) {
      var u = { id: "demo-" + correo.toLowerCase().replace(/[^a-z0-9]/g, ""), email: correo.toLowerCase(), metodo: metodo };
      ls("etc_demo_sesion", JSON.stringify(u));
      return u;
    };
    var pausa = function (v) { return new Promise(function (r) { setTimeout(function () { r(v); }, 250); }); };
    return {
      listo: function () { return Promise.resolve(); },
      enviarCodigo: function () { return pausa(null); },
      verificar: function (correo, codigo) {
        return pausa().then(function () {
          if (codigo !== "123456") throw new Error("El código no es válido o ya venció.");
          return entrar(correo, "correo");
        });
      },
      google: function () { return pausa().then(function () { return entrar("usuario.google@demo.co", "google"); }); },
      usuario: function () { return Promise.resolve(sesion()); },
      perfil: function (u) { return Promise.resolve(perfiles()[u.id] || null); },
      guardarPerfil: function (u, p) { var t = perfiles(); t[u.id] = p; ls("etc_demo_perfiles", JSON.stringify(t)); return pausa(null); },
      boletin: function (u) { var t = perfiles(); t[u.id] = Object.assign({}, t[u.id], { acepta_comunicaciones: true }); ls("etc_demo_perfiles", JSON.stringify(t)); return pausa(null); },
      plan: function () { return Promise.resolve("gratis"); },
      salir: function () { ls("etc_demo_sesion", null); return Promise.resolve(); },
    };
  }

  function apiSupabase() {
    var cliente = null, carga = null;
    var origen = new URL(PREF + "acceso.html", location.href).href;
    var origenVentana = origen + "?ventana=1";
    function listo() {
      if (cliente) return Promise.resolve(cliente);
      if (!carga) {
        carga = new Promise(function (ok, mal) {
          var s = document.createElement("script");
          s.src = PREF + "assets/supabase.js";
          s.onload = function () {
            cliente = window.supabase.createClient(CFG.supabase_url, CFG.supabase_clave_publica, {
              auth: { flowType: "implicit", persistSession: true, autoRefreshToken: true, detectSessionInUrl: false, storageKey: "etc-sesion" },
            });
            ok(cliente);
          };
          s.onerror = function () { carga = null; mal(new Error("No se pudo cargar el servicio de registro. Revisa tu conexión.")); };
          document.head.appendChild(s);
        });
      }
      return carga;
    }
    var falla = function (r) { if (r.error) throw new Error(traducir(r.error.message)); return r.data; };
    return {
      listo: listo,
      enviarCodigo: function (correo) {
        return listo().then(function (c) { return c.auth.signInWithOtp({ email: correo, options: { shouldCreateUser: true } }); }).then(falla);
      },
      verificar: function (correo, codigo) {
        return listo().then(function (c) { return c.auth.verifyOtp({ email: correo, token: codigo, type: "email" }); })
          .then(falla).then(function (d) { return d.user; });
      },
      google: function (ventana) {
        return listo().then(function (c) {
          if (!ventana) {
            try { sessionStorage.setItem("etc_volver", location.href); } catch (e) {}
            return c.auth.signInWithOAuth({ provider: "google", options: { redirectTo: origen, queryParams: { prompt: "select_account" } } })
              .then(falla).then(function () { return new Promise(function () {}); });   // la página se va a Google
          }
          // incrustado (Google Sites): Google no se deja abrir dentro de un marco; se usa una ventana emergente
          return c.auth.signInWithOAuth({ provider: "google", options: { redirectTo: origenVentana, skipBrowserRedirect: true, queryParams: { prompt: "select_account" } } })
            .then(falla).then(function (d) {
              ventana.location.href = d.url;
              return new Promise(function (ok, mal) {
                var vigia = setInterval(function () { if (ventana.closed) { clearInterval(vigia); setTimeout(function () { mal(new Error("Se cerró la ventana de Google antes de terminar.")); }, 800); } }, 600);
                window.addEventListener("message", function oir(e) {
                  if (e.origin !== location.origin || !e.data || e.data.tipo !== "etc-sesion") return;
                  window.removeEventListener("message", oir); clearInterval(vigia);
                  c.auth.setSession({ access_token: e.data.access_token, refresh_token: e.data.refresh_token })
                    .then(falla).then(function (s) { ok(s.user); }, mal);
                });
              });
            });
        });
      },
      usuario: function () {
        return listo().then(function (c) { return c.auth.getUser(); }).then(function (r) { return r.data && r.data.user || null; });
      },
      perfil: function (u) {
        return listo().then(function (c) { return c.from("perfiles").select("nombre,perfil,celular,acepta_comunicaciones").eq("id", u.id).maybeSingle(); })
          .then(falla);
      },
      boletin: function (u) {   // activa el boletín de novedades por correo (casilla opcional de comunicaciones)
        return listo().then(function (c) { return c.from("perfiles").update({ acepta_comunicaciones: true }).eq("id", u.id); }).then(falla);
      },
      guardarPerfil: function (u, p) {
        var fila = {
          id: u.id, nombre: p.nombre, perfil: p.perfil, celular: p.celular || null,
          autoriza_datos: p.autoriza_datos === true, version_politica: CFG.version_politica || "1.0", acepta_comunicaciones: !!p.acepta_comunicaciones,
          ciudad: p.ciudad || null, pais: p.pais || null,
        };
        return listo().then(function (c) {
          return c.from("perfiles").upsert(fila).then(function (r) {
            // si la base todavía no tiene las columnas ciudad y país (esquema sin actualizar), el registro no se pierde
            if (r.error && /ciudad|pais/i.test(r.error.message || "")) { delete fila.ciudad; delete fila.pais; return c.from("perfiles").upsert(fila); }
            return r;
          });
        }).then(falla);
      },
      plan: function (u) {
        return listo().then(function (c) { return c.from("planes").select("plan,vence").eq("usuario", u.id).maybeSingle(); })
          .then(function (r) { var d = r.data; return d && d.plan && (!d.vence || new Date(d.vence) > new Date()) ? d.plan : "gratis"; },
            function () { return "gratis"; });
      },
      salir: function () { return listo().then(function (c) { return c.auth.signOut(); }); },
    };
  }

  function traducir(m) {
    m = String(m || "");
    if (/rate limit|security purposes|only request this after/i.test(m)) return "Ya te enviamos un código hace poco. Espera un minuto e inténtalo de nuevo.";
    if (/expired|invalid|not found/i.test(m) && /token|otp|code/i.test(m)) return "El código no es válido o ya venció. Pide uno nuevo.";
    if (/invalid.*email|email.*invalid/i.test(m)) return "Ese correo no parece válido.";
    if (/signups not allowed/i.test(m)) return "El registro está cerrado por el momento.";
    if (/sending .*email|confirmation email|magic link email/i.test(m))
      return "No pudimos enviarte el código en este momento. Inténtalo en unos minutos o entra con Google.";
    if (/fetch|network/i.test(m)) return "No hay conexión con el servicio de registro. Revisa tu internet.";
    return m || "Algo salió mal. Inténtalo de nuevo.";
  }

  /* ---------------------------------------------------------------- estado de la cuenta */
  function fijarCuenta(c) {
    cuenta = c;
    ls("etc_cuenta", c ? JSON.stringify(c) : null);
    pintarBarra();
    try { document.dispatchEvent(new CustomEvent("etc-cuenta", { detail: c })); } catch (e) {}
    rutear();
  }

  /* ---------------------------------------------------------------- versión según el plan
     La premium (estatuto.tribudata.co) es para los usuarios con plan premium; la gratuita (estatuto.estudioypracticataci.com)
     para los demás. Las dos comparten la base de usuarios: al ingresar, cada quien queda en la versión de su plan, en la
     misma página que estaba consultando. */
  var SITIO = CFG.sitio || "";
  var LIBRES = /(^|\/)(index\.html)?$|(acceso|baja|privacidad|terminos|preliminar)\.html$/;
  function destino(base) {
    var ruta = location.pathname.replace(/^\/+/, "");
    if (SITIO === "premium" && /^res227/.test(ruta)) ruta = "";        // la gratuita no lleva la Resolución 227
    return base.replace(/\/?$/, "/") + ruta + location.search + location.hash;
  }
  var enBienvenida = false;
  function rutear() {
    if (!cuenta || !SITIO || EMBEBIDO || enBienvenida) return false;
    if (SITIO === "premium" && cuenta.plan !== "premium" && CFG.url_gratuito) { location.replace(destino(CFG.url_gratuito)); return true; }
    if (SITIO === "gratuito" && cuenta.plan === "premium" && CFG.url_premium) { location.replace(destino(CFG.url_premium)); return true; }
    return false;
  }
  window.ETC_CUENTA = { actual: function () { return cuenta; }, abrir: function () { mostrar(false, true); },
    boletin: function () { if (cuenta) pasoBoletin(); else { quiereBoletin = true; mostrar(false, true); } } };
  var quiereBoletin = false;   // llegó desde «Recibir por correo» (la casilla de novedades ya viene marcada siempre)

  /* «Recibir por correo» con la cuenta ya creada: muestra si el boletín está activo y permite activarlo */
  function pasoBoletin() {
    if (!REAL && !DEMO) return;
    var caja = marco('<div class="cta-cab"><span class="cta-sello">Boletín</span><h2 id="cta-tit">Novedades por correo</h2>' +
      '<p class="cta-lead cta-bol-txt">Revisando tu suscripción…</p></div><p class="cta-err" role="alert" hidden></p>');
    var txt = caja.querySelector(".cta-bol-txt"), err = caja.querySelector(".cta-err"), usuario = null;
    var fallo = function (e) { err.textContent = traducir(e && e.message || e); err.hidden = false; ocupado(caja, false); };
    var listoBol = function (u) {
      txt.innerHTML = "Tu boletín está activo: las novedades del día te llegan a <b>" + esc(u.email || (cuenta && cuenta.correo) || "") +
        "</b>, como máximo un correo al día. Puedes darte de baja desde el enlace de cada correo.";
      var b = document.createElement("button"); b.type = "button"; b.className = "btn cta-prim cta-ancho"; b.textContent = "Listo";
      b.addEventListener("click", cerrar); caja.appendChild(b); setTimeout(function () { b.focus(); }, 30);
    };
    api.usuario().then(function (u) {
      if (!u) { fijarCuenta(null); quiereBoletin = true; mostrar(false, true); return; }
      usuario = u;
      return api.perfil(u).then(function (p) {
        if (p && p.acepta_comunicaciones) return listoBol(u);
        txt.innerHTML = "Recibe en <b>" + esc(u.email || "") + "</b> los cambios del Estatuto, la doctrina, la jurisprudencia y el CTCP, " +
          "como máximo un correo al día.";
        var b = document.createElement("button"); b.type = "button"; b.className = "btn cta-prim cta-ancho"; b.textContent = "Activar el boletín";
        b.addEventListener("click", function () {
          err.hidden = true; ocupado(caja, true);
          api.boletin(usuario).then(function () { ocupado(caja, false); b.remove(); listoBol(usuario); }, fallo);
        });
        caja.appendChild(b); setTimeout(function () { b.focus(); }, 30);
      });
    }).catch(fallo);
  }

  function completar(u) {
    // tras iniciar sesión: si ya tiene perfil queda registrado; si no, se le pide
    return api.perfil(u).then(function (p) {
      if (p && p.nombre) {
        return api.plan(u).then(function (plan) {
          fijarCuenta({ id: u.id, correo: u.email, nombre: p.nombre, plan: plan, verificado: Date.now() });
          return true;
        });
      }
      return false;
    });
  }

  /* ---------------------------------------------------------------- barra: Ingresar / Mi cuenta */
  var hueco = document.querySelector(".cuenta-barra");
  function iniciales(n) { return (n || "?").split(/\s+/).filter(Boolean).slice(0, 2).map(function (w) { return w[0]; }).join("").toUpperCase(); }
  function pintarBarra() {
    if (!hueco) return;
    if (!cuenta) {
      hueco.innerHTML = '<button type="button" class="btn-ingresar" aria-label="Ingresar o registrarse gratis">Ingresar</button>';
      hueco.firstChild.addEventListener("click", function () { mostrar(false, true); });
      return;
    }
    hueco.innerHTML = '<button type="button" class="btn-cuenta" aria-haspopup="true" aria-expanded="false" title="' + esc(cuenta.nombre) + '">' + esc(iniciales(cuenta.nombre)) + "</button>" +
      '<div class="menu-cuenta" hidden><p class="mc-nombre">' + esc(cuenta.nombre) + '</p><p class="mc-correo">' + esc(cuenta.correo || "") + "</p>" +
      '<p class="mc-plan">Plan ' + (cuenta.plan === "premium" ? "premium" : "Freemium") + "</p>" +
      '<a href="' + PREF + 'privacidad.html">Tratamiento de datos</a><button type="button" class="mc-salir">Cerrar sesión</button></div>';
    var b = hueco.querySelector(".btn-cuenta"), m = hueco.querySelector(".menu-cuenta");
    b.addEventListener("click", function (e) { e.stopPropagation(); m.hidden = !m.hidden; b.setAttribute("aria-expanded", String(!m.hidden)); });
    document.addEventListener("click", function (e) { if (!hueco.contains(e.target)) { m.hidden = true; b.setAttribute("aria-expanded", "false"); } });
    hueco.querySelector(".mc-salir").addEventListener("click", function () {
      api.salir().catch(function () {}).then(function () { fijarCuenta(null); ls("etc_uso_seg", "0"); ls("etc_avisos", "0"); location.reload(); });
    });
  }

  /* ---------------------------------------------------------------- ventana */
  var velo = null;
  function cerrar() {
    if (!velo || obligatorio) return;
    velo.remove(); velo = null; abierto = false;
    body.classList.remove("cta-abierta");
  }
  function marco(html) {
    if (!velo) {
      velo = document.createElement("div");
      velo.className = "cta-velo";
      velo.innerHTML = '<div class="cta" role="dialog" aria-modal="true" aria-labelledby="cta-tit"></div>';
      body.appendChild(velo);
      velo.addEventListener("click", function (e) { if (e.target === velo) cerrar(); });
    }
    abierto = true;
    body.classList.add("cta-abierta");
    var caja = velo.firstChild;
    caja.innerHTML = (obligatorio ? "" : '<button type="button" class="cta-x" aria-label="Cerrar">×</button>') + html;
    var x = caja.querySelector(".cta-x");
    if (x) x.addEventListener("click", cerrar);
    var f = caja.querySelector("input:not([type=checkbox]),button.cta-google");
    if (f) setTimeout(function () { f.focus(); }, 30);
    return caja;
  }
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && abierto) cerrar(); });

  var G = '<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.9 1.2 8 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/><path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.9 1.2 8 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/><path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg>';
  var POLITICA = '<a href="' + PREF + 'privacidad.html" target="_blank" rel="noopener">política de tratamiento de datos</a>';

  function mostrar(esAviso, voluntario) {
    if (cuenta) return;
    if (esAviso) { ls("etc_avisos", String(num("etc_avisos") + 1)); }
    var n = num("etc_avisos");
    obligatorio = !voluntario && n >= OBLIG;
    if (!REAL && !DEMO) return;
    if (api.listo) api.listo().catch(function () {});
    pasoInicio(n, voluntario);
  }

  function pie(n, voluntario) {
    if (obligatorio && SITIO === "premium") return '<p class="cta-nota cta-obl">Esta página es parte de la versión premium.</p>';
    if (obligatorio) return '<p class="cta-nota cta-obl">Para seguir consultando necesitas registrarte. <b>Sigue siendo gratis.</b></p>';
    if (voluntario || !n) return "";
    var quedan = OBLIG - 1 - n;
    return '<p class="cta-nota"><button type="button" class="cta-luego">Ahora no</button> · ' +
      (quedan > 0 ? "Te lo recordaremos en " + Math.max(1, Math.round(PERIODO / 60)) + " min (aviso " + n + " de " + (OBLIG - 1) + ")."
        : "Aviso " + n + " de " + (OBLIG - 1) + ": en el siguiente el registro ya será necesario.") + "</p>";
  }

  function cabecera(voluntario) {
    if (SITIO === "premium")
      return '<div class="cta-cab"><span class="cta-sello">Premium</span><h2 id="cta-tit">Ingresa a la versión premium</h2>' +
        '<p class="cta-lead">El Estatuto Tributario de Tribudata.co con su reglamentación, la doctrina DIAN, la jurisprudencia del Consejo de Estado ' +
        'y los conceptos del CTCP es para los usuarios con plan <b>premium</b>. Ingresa con tu cuenta.' +
        (CFG.url_gratuito ? ' Si aún no tienes plan premium, consulta gratis la <a href="' + esc(destino(CFG.url_gratuito)) + '">versión gratuita en E&amp;P</a>.' : "") + "</p></div>";
    if (CFG.marca === "ep")
      return '<div class="cta-cab">' + (CFG.logo_ep ? '<div class="cta-logo-ep">' + CFG.logo_ep + "</div>" : "") + '<span class="cta-sello">E&amp;P · Gratuita</span><h2 id="cta-tit">' + (voluntario ? "Ingresa o regístrate" : "Regístrate gratis para seguir consultando") + "</h2>" +
        '<p class="cta-lead">La consulta del Estatuto Tributario concordado con el Decreto 1625 de 2016 en Estudio y Práctica TACI es <b>gratuita</b>. ' +
        "Pedimos el registro para cuidar el servicio y evitar el uso abusivo.</p></div>";
    return '<div class="cta-cab"><span class="cta-sello">Freemium</span><h2 id="cta-tit">' + (voluntario ? "Ingresa o regístrate" : "Regístrate gratis para seguir consultando") + "</h2>" +
      '<p class="cta-lead">El registro no tiene costo: con el plan <b>Freemium</b> la consulta del Estatuto Tributario de Tribudata.co es <b>gratuita</b>. ' +
      "Lo pedimos para cuidar el servicio y evitar el uso abusivo.</p></div>";
  }

  function pasoInicio(n, voluntario) {
    var caja = marco(
      cabecera(voluntario) +
      (CFG.google === false ? "" : '<button type="button" class="cta-google">' + G + "<span>Continuar con Google</span></button>" +
        '<div class="cta-o"><span>o con tu correo</span></div>') +
      '<form class="cta-form" novalidate><label class="cta-lbl" for="cta-correo">Correo electrónico</label>' +
      '<div class="cta-fila"><input id="cta-correo" type="email" autocomplete="email" inputmode="email" placeholder="nombre@correo.com" required>' +
      '<button type="submit" class="btn cta-prim">Enviarme un código</button></div>' +
      '<p class="cta-ayuda">Te llega un código de 6 dígitos. Sin contraseñas. Si ya tienes cuenta, también entras así.</p>' +
      '<p class="cta-err" role="alert" hidden></p></form>' +
      '<p class="cta-legal">Al continuar aceptas la ' + POLITICA + " de Tribudata.co.</p>" + pie(n, voluntario));
    var err = caja.querySelector(".cta-err");
    var fallo = function (e) { err.textContent = e.message || String(e); err.hidden = false; ocupado(caja, false); };
    var luego = caja.querySelector(".cta-luego");
    if (luego) luego.addEventListener("click", cerrar);
    var g = caja.querySelector(".cta-google");
    if (g) g.addEventListener("click", function () {
      err.hidden = true; ocupado(caja, true);
      var w = null;
      if (EMBEBIDO && !DEMO) {
        w = window.open("", "etc_google", "width=520,height=680");
        if (!w) { fallo(new Error("Tu navegador bloqueó la ventana de Google. Permite ventanas emergentes o usa tu correo.")); return; }
        try { w.document.write('<p style="font:16px system-ui;padding:24px">Abriendo Google…</p>'); } catch (e) {}
      }
      api.google(w).then(tras, function (e) { if (w && !w.closed) w.close(); fallo(e); });
    });
    caja.querySelector(".cta-form").addEventListener("submit", function (e) {
      e.preventDefault();
      var correo = caja.querySelector("#cta-correo").value.trim();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(correo)) { fallo(new Error("Escribe un correo válido.")); return; }
      err.hidden = true; ocupado(caja, true);
      api.enviarCodigo(correo).then(function () { pasoCodigo(correo, n, voluntario); }, fallo);
    });
  }

  function pasoCodigo(correo, n, voluntario) {
    var caja = marco(
      '<div class="cta-cab"><h2 id="cta-tit">Revisa tu correo</h2><p class="cta-lead">Enviamos un código a <b>' + esc(correo) + "</b>. " +
      "Escríbelo aquí (revisa también la carpeta de spam).</p></div>" +
      '<form class="cta-form" novalidate><label class="cta-lbl" for="cta-codigo">Código</label>' +
      '<div class="cta-fila"><input id="cta-codigo" class="cta-codigo" inputmode="numeric" autocomplete="one-time-code" maxlength="10" placeholder="••••••" required>' +
      '<button type="submit" class="btn cta-prim">Ingresar</button></div>' +
      '<p class="cta-err" role="alert" hidden></p>' +
      '<p class="cta-ayuda"><button type="button" class="cta-link cta-reenviar" disabled>Reenviar código (60)</button> · <button type="button" class="cta-link cta-otro">Usar otro correo</button></p></form>' +
      pie(n, voluntario));
    var err = caja.querySelector(".cta-err");
    var fallo = function (e) { err.textContent = e.message || String(e); err.hidden = false; ocupado(caja, false); };
    var luego = caja.querySelector(".cta-luego");
    if (luego) luego.addEventListener("click", cerrar);
    var re = caja.querySelector(".cta-reenviar"), t = 60;
    var reloj = setInterval(function () { t--; if (!caja.isConnected) return clearInterval(reloj); re.textContent = t > 0 ? "Reenviar código (" + t + ")" : "Reenviar código"; if (t <= 0) { re.disabled = false; clearInterval(reloj); } }, 1000);
    re.addEventListener("click", function () { api.enviarCodigo(correo).then(function () { pasoCodigo(correo, n, voluntario); }, fallo); });
    caja.querySelector(".cta-otro").addEventListener("click", function () { pasoInicio(n, voluntario); });
    caja.querySelector(".cta-form").addEventListener("submit", function (e) {
      e.preventDefault();
      var codigo = caja.querySelector("#cta-codigo").value.replace(/\D/g, "");
      if (codigo.length < 6) { fallo(new Error("El código tiene 6 dígitos.")); return; }
      err.hidden = true; ocupado(caja, true);
      api.verificar(correo, codigo).then(tras, fallo);
    });
  }

  function tras(u) {
    if (!u) return;
    completar(u).then(function (ya) {
      if (ya) bienvenida(); else pasoPerfil(u);
    }, function () { pasoPerfil(u); });
  }

  function pasoPerfil(u) {
    var oblCel = !!CFG.celular_obligatorio;
    var caja = marco(
      '<div class="cta-cab"><h2 id="cta-tit">Completa tu registro</h2><p class="cta-lead">Un último paso. Ingresaste como <b>' + esc(u.email || "") + "</b>.</p></div>" +
      '<form class="cta-form cta-perfil" novalidate>' +
      '<label class="cta-lbl" for="cta-nombre">Nombre completo</label><input id="cta-nombre" autocomplete="name" maxlength="120" required>' +
      '<label class="cta-lbl" for="cta-perfil">Profesión o perfil</label><select id="cta-perfil" required><option value="">Selecciona…</option>' +
      PERFILES.map(function (p) { return "<option>" + esc(p) + "</option>"; }).join("") + "</select>" +
      '<label class="cta-lbl" for="cta-ciudad">Ciudad</label><div class="cta-ac"><input id="cta-ciudad" autocomplete="off" maxlength="120" required ' +
      'role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="cta-ciudad-lista" placeholder="Escribe y elige tu ciudad">' +
      '<ul class="cta-ac-lista" id="cta-ciudad-lista" role="listbox" hidden></ul></div>' +
      '<div class="cta-pais" hidden><label class="cta-lbl" for="cta-pais">País</label><input id="cta-pais" autocomplete="country-name" maxlength="60" placeholder="País donde vives"></div>' +
      '<label class="cta-lbl" for="cta-cel">Celular' + (oblCel ? "" : ' <span class="cta-opc">(opcional)</span>') + '</label><input id="cta-cel" type="tel" autocomplete="tel" inputmode="tel" maxlength="20" placeholder="300 123 4567"' + (oblCel ? " required" : "") + ">" +
      '<label class="cta-chk cta-chk-obl"><input type="checkbox" id="cta-autoriza" required aria-describedby="cta-autoriza-nota"> <span>Autorizo a ' + esc(CFG.responsable || "Tribudata.co") +
      " el tratamiento de mis datos personales para gestionar mi cuenta y el servicio, según la " + POLITICA + " (Ley 1581 de 2012). <span class=\"cta-req\">(Obligatorio)</span></span></label>" +
      '<p class="cta-nota-obl" id="cta-autoriza-nota">Sin esta autorización no podemos crear tu cuenta.</p>' +
      '<label class="cta-chk"><input type="checkbox" id="cta-comunic" checked> <span>Quiero mantenerme actualizado y recibir ofertas, incluidas las de los futuros planes premium. <span class="cta-opc">(Opcional - Puedes desmarcar la casilla si no quieres recibir estas actualizaciones y ofertas)</span></span></label>' +
      '<p class="cta-err" role="alert" hidden></p><button type="submit" class="btn cta-prim cta-ancho" disabled>Guardar y continuar</button></form>');
    var err = caja.querySelector(".cta-err");
    var fallo = function (e) { err.textContent = e.message || String(e); err.hidden = false; ocupado(caja, false); };
    /* la autorización de datos es obligatoria: sin ella el botón no se habilita y el registro no se envía */
    var autoriza = caja.querySelector("#cta-autoriza"), enviar = caja.querySelector(".cta-perfil .cta-prim");
    var revisar = function () { enviar.disabled = !autoriza.checked; caja.querySelector(".cta-chk-obl").classList.toggle("cta-chk-ok", autoriza.checked); };
    autoriza.addEventListener("change", function () { revisar(); if (autoriza.checked) err.hidden = true; });
    revisar();
    var ciudad = campoCiudad(caja);
    caja.querySelector(".cta-form").addEventListener("submit", function (e) {
      e.preventDefault();
      var p = {
        nombre: caja.querySelector("#cta-nombre").value.trim().replace(/\s+/g, " "),
        perfil: caja.querySelector("#cta-perfil").value,
        celular: caja.querySelector("#cta-cel").value.trim(),
        acepta_comunicaciones: caja.querySelector("#cta-comunic").checked,
        autoriza_datos: autoriza.checked,
        ciudad: ciudad.valor(), pais: ciudad.pais(),
      };
      if (p.nombre.length < 3) return fallo(new Error("Escribe tu nombre completo."));
      if (!p.perfil) return fallo(new Error("Selecciona tu profesión o perfil."));
      if (!p.ciudad) { caja.querySelector("#cta-ciudad").focus(); return fallo(new Error("Escribe tu ciudad y elígela de la lista (o «Otro país»).")); }
      if (p.ciudad === OTRO_PAIS && p.pais.length < 2) { caja.querySelector("#cta-pais").focus(); return fallo(new Error("Escribe el país donde vives.")); }
      if ((p.celular || oblCel) && !/^\+?[\d\s-]{7,20}$/.test(p.celular)) return fallo(new Error("Revisa el número de celular."));
      if (!p.autoriza_datos) { revisar(); autoriza.focus(); return fallo(new Error("Para registrarte debes autorizar el tratamiento de tus datos personales.")); }
      err.hidden = true; ocupado(caja, true);
      api.guardarPerfil(u, p).then(function () {
        enBienvenida = true;
        fijarCuenta({ id: u.id, correo: u.email, nombre: p.nombre, plan: "gratis", verificado: Date.now() });
        enBienvenida = false;
        bienvenida();
      }, fallo);
    });
  }

  /* Ciudad: municipios de Colombia filtrados al escribir (sin tildes ni mayúsculas) y «Otro país», que abre el campo País */
  var OTRO_PAIS = "Otro país";
  var municipios = null;
  function cargarMunicipios() {
    if (window.ETC_MUNICIPIOS) return Promise.resolve(window.ETC_MUNICIPIOS);
    if (!municipios) municipios = new Promise(function (ok) {
      var s = document.createElement("script"); s.src = PREF + "assets/municipios.js";
      s.onload = function () { ok(window.ETC_MUNICIPIOS || []); }; s.onerror = function () { ok([]); };
      document.head.appendChild(s);
    });
    return municipios;
  }
  function sinTildes(t) { return String(t || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\s+/g, " ").trim(); }
  function campoCiudad(caja) {
    var inp = caja.querySelector("#cta-ciudad"), ul = caja.querySelector("#cta-ciudad-lista"),
      bloquePais = caja.querySelector(".cta-pais"), pais = caja.querySelector("#cta-pais");
    var lista = [], elegida = "", activo = -1, vistas = [];
    cargarMunicipios().then(function (l) { lista = l; });
    function elegir(v) {
      elegida = v; inp.value = v; ul.hidden = true; inp.setAttribute("aria-expanded", "false");
      bloquePais.hidden = v !== OTRO_PAIS;
      if (v === OTRO_PAIS) setTimeout(function () { pais.focus(); }, 0);
    }
    function pintar() {
      var q = sinTildes(inp.value);
      if (!q) { ul.hidden = true; inp.setAttribute("aria-expanded", "false"); return; }
      var empiezan = [], contienen = [];
      lista.forEach(function (m) {
        var n = sinTildes(m), c = n.split(",")[0];
        if (c.indexOf(q) === 0) empiezan.push(m); else if (n.indexOf(q) >= 0) contienen.push(m);
      });
      vistas = empiezan.concat(contienen).slice(0, 8);
      vistas.push(OTRO_PAIS);
      activo = -1;
      ul.innerHTML = vistas.map(function (m, i) {
        return '<li role="option" id="cta-ciu-' + i + '" data-i="' + i + '"' + (m === OTRO_PAIS ? ' class="cta-ac-otro"' : "") + ">" + esc(m) + "</li>";
      }).join("");
      ul.hidden = false; inp.setAttribute("aria-expanded", "true");
    }
    function marcar(i) {
      activo = i;
      Array.prototype.forEach.call(ul.children, function (li, j) { li.classList.toggle("activo", j === i); li.setAttribute("aria-selected", j === i ? "true" : "false"); });
      if (i >= 0) inp.setAttribute("aria-activedescendant", "cta-ciu-" + i); else inp.removeAttribute("aria-activedescendant");
    }
    inp.addEventListener("input", function () { elegida = ""; bloquePais.hidden = true; pintar(); });
    inp.addEventListener("focus", function () { if (inp.value && !elegida) pintar(); });
    inp.addEventListener("keydown", function (e) {
      if (ul.hidden) return;
      if (e.key === "ArrowDown") { e.preventDefault(); marcar(Math.min(activo + 1, vistas.length - 1)); }
      else if (e.key === "ArrowUp") { e.preventDefault(); marcar(Math.max(activo - 1, 0)); }
      else if (e.key === "Enter" && activo >= 0) { e.preventDefault(); elegir(vistas[activo]); }
      else if (e.key === "Escape") { ul.hidden = true; inp.setAttribute("aria-expanded", "false"); }
    });
    ul.addEventListener("mousedown", function (e) {
      var li = e.target.closest("li"); if (!li) return;
      e.preventDefault(); elegir(vistas[Number(li.getAttribute("data-i"))]);
    });
    inp.addEventListener("blur", function () {
      setTimeout(function () {
        ul.hidden = true; inp.setAttribute("aria-expanded", "false");
        if (!elegida) {           // escrita completa sin elegirla de la lista: se acepta si coincide con un municipio
          var q = sinTildes(inp.value), m = lista.filter(function (x) { return sinTildes(x) === q || sinTildes(x.split(",")[0]) === q; });
          if (m.length === 1) elegir(m[0]); else if (q === sinTildes(OTRO_PAIS)) elegir(OTRO_PAIS);
        }
      }, 120);
    });
    return { valor: function () { return elegida; }, pais: function () { return elegida === OTRO_PAIS ? pais.value.trim().replace(/\s+/g, " ") : ""; } };
  }

  function bienvenida() {
    obligatorio = false;
    var caja = marco('<div class="cta-cab cta-ok"><h2 id="cta-tit">¡Listo, ' + esc((cuenta && cuenta.nombre || "").split(" ")[0]) + "!</h2>" +
      '<p class="cta-lead">' + (SITIO === "premium" && (!cuenta || cuenta.plan !== "premium")
        ? "Tu cuenta quedó activa. Mientras activamos tu plan premium, la consulta sigue en la versión gratuita de E&amp;P."
        : CFG.marca === "ep" ? "Tu cuenta quedó activa. Ya puedes seguir consultando sin interrupciones."
        : "Tu cuenta Freemium quedó activa. Ya puedes seguir consultando sin interrupciones.") + "</p></div>" +
      '<button type="button" class="btn cta-prim cta-ancho cta-seguir">Seguir consultando</button>');
    caja.querySelector(".cta-seguir").addEventListener("click", function () { obligatorio = false; cerrar(); rutear(); });
    setTimeout(function () { if (caja.isConnected) caja.querySelector(".cta-seguir").focus(); }, 30);
  }

  function ocupado(caja, si) {
    caja.classList.toggle("cta-ocupado", si);
    Array.prototype.forEach.call(caja.querySelectorAll("button,input,select"), function (b) { if (!b.classList.contains("cta-x")) b.disabled = si; });
  }

  /* ---------------------------------------------------------------- reloj de uso */
  function iniciarReloj() {
    var paso = Math.max(1, Math.min(5, Math.floor(PERIODO / 3)));
    setInterval(function () {
      if (cuenta || abierto || document.visibilityState !== "visible") return;
      var intro = document.getElementById("intro");
      if (intro && document.documentElement.classList.contains("con-intro")) {
        var st = getComputedStyle(intro);
        if (st.display !== "none" && st.visibility !== "hidden" && Number(st.opacity) > 0.05) return;   // el intro no cuenta
      }
      var uso = num("etc_uso_seg") + paso;
      ls("etc_uso_seg", String(uso));
      if (uso >= (num("etc_avisos") + 1) * PERIODO) mostrar(true);
    }, paso * 1000);
  }

  /* ---------------------------------------------------------------- arranque */
  pintarBarra();
  var sesionGuardada = (function () { try { return !!localStorage.getItem(DEMO ? "etc_demo_sesion" : "etc-sesion"); } catch (e) { return false; } })();
  if (!cuenta && sesionGuardada) {
    // volvió de Google o tiene sesión sin perfil: completar el registro
    api.usuario().then(function (u) {
      if (!u) return;
      completar(u).then(function (ya) { if (!ya) { obligatorio = num("etc_avisos") >= OBLIG; pasoPerfil(u); } });
    }).catch(function () {});
  } else if (cuenta && !DEMO && Date.now() - (cuenta.verificado || 0) > 864e5) {
    // revalidación diaria en segundo plano (sesión vencida o cerrada en otro equipo)
    setTimeout(function () {
      api.usuario().then(function (u) {
        if (!u || u.id !== cuenta.id) { fijarCuenta(null); return; }
        return api.plan(u).then(function (plan) { cuenta.plan = plan; cuenta.verificado = Date.now(); fijarCuenta(cuenta); });
      }).catch(function () {});
    }, 4000);
  }
  if (cuenta && rutear()) return;
  if (SITIO === "premium" && !cuenta && !sesionGuardada && !LIBRES.test(location.pathname)) {
    ls("etc_avisos", String(Math.max(num("etc_avisos"), OBLIG)));       // la premium no tiene periodo de prueba
    mostrar(false);
  } else if (!cuenta && num("etc_avisos") >= OBLIG && !sesionGuardada) mostrar(false);
  iniciarReloj();
})();
