/* Marco Técnico Contable — Tribudata.co
   Buscador del marco técnico (normas, artículos de la Ley 1314 y del DUR 2420, conceptos y orientaciones del CTCP)
   y filtros de las fichas. La vista rápida de los conceptos la abre app.js (enlaces a.ref[data-ref]). Sin dependencias. */
(function () {
  "use strict";
  var $ = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };
  var norm = function (s) { return (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); };
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var P = document.body.getAttribute("data-prefijo") || "";
  var STOP = { de: 1, la: 1, el: 1, los: 1, las: 1, del: 1, en: 1, y: 1, o: 1, a: 1, por: 1, para: 1, con: 1, que: 1, se: 1, un: 1, una: 1, al: 1, lo: 1, su: 1, sus: 1, no: 1 };
  var ETQ = { g1: "Grupo 1", g2: "Grupo 2", g3: "Grupo 3", ase: "Aseguramiento", otr: "Otros" };
  var EST = { v: ["Vigente", "vigente"], p: ["Vigencia futura o en proyecto", "aclarado"], s: ["Sustituida o derogada", "derogado"], pa: ["Vigente con transición", "modificado"] };
  var datos = null, cargando = null;

  function cargar() {
    if (datos) return Promise.resolve(datos);
    if (!cargando) cargando = fetch(P + "data/mtc/busqueda.json").then(function (r) { return r.json(); }).then(function (d) {
      d.nn = d.n.map(function (x) { return norm(x[1] + " " + x[2] + " " + x[0].replace("-", " ")); });
      d.nh = d.n.map(function (x) { return norm(x[6] || ""); });
      d.nb = d.n.map(function (x) { return norm(x[7] || ""); });
      d.pos = {}; d.n.forEach(function (x, i) { d.pos[x[0]] = i; });
      d.an = d.a.map(function (x) { return norm((x[0] === "l1314" ? "ley 1314 articulo " : "dur 2420 decreto 2420 articulo ") + x[1] + " " + x[2]); });
      d.ab = d.a.map(function (x) { return norm(x[3] || ""); });
      d.gl = {}; d.c.forEach(function (x) { (x[7] || "").split(" ").forEach(function (k) { if (k) d.gl[k] = (d.gl[k] || 0) + 1; }); });
      d.cn = d.c.map(function (x) { return norm(x[1] + " " + x[2] + " " + x[3] + " " + x[5] + (x[6] ? " orientacion tecnica dot dop" : " concepto")); });
      datos = d; return d;
    });
    return cargando;
  }

  /* consultas con forma de norma: «NIC 16», «niif 9», «sección 29», «capítulo XI», «NIA 700», «concepto 251 de 2026» */
  function claveExacta(q) {
    var m = norm(q).match(/\b(nic|niif|ciniif|sic|nia|nicc|nier|niea|nisr|ias|ifrs)\s*-?\s*(\d{1,4})\b/);
    if (m) return ({ ias: "nic", ifrs: "niif" }[m[1]] || m[1]) + "-" + (+m[2]);
    m = norm(q).match(/\bseccion\s+(\d{1,2})\b/); if (m && +m[1] <= 35) return "pymes-" + (+m[1]);
    m = norm(q).match(/\bcapitulo\s+([ivx]{1,4})\b/); if (m) return "micro-" + m[1];
    return null;
  }
  function conceptoExacto(q) {
    var m = norm(q).match(/(?:concepto|ctcp)?\s*(\d{1,4})\s*(?:de|del|-|\/)\s*(20\d\d)/) || norm(q).match(/(20\d\d)\s*-\s*(\d{1,4})/);
    if (!m) return null;
    var anio = m[2] && m[2].length === 4 ? m[2] : m[1], num = m[2] && m[2].length === 4 ? m[1] : m[2];
    return { anio: anio, num: String(+num) };
  }

  /* raíces simples para que «arrendamiento» encuentre «arrendamientos» y «deterioro» encuentre «deterioros» */
  function raiz(t) { return t.length > 5 ? t.replace(/(es|s)$/, "") : t; }
  function contiene(h, toks) { return toks.every(function (t) { return h.indexOf(t) >= 0; }); }

  function buscar(d, q, marco) {
    var toks = norm(q).split(/[^a-z0-9.]+/).filter(function (t) { return t && !STOP[t]; }).map(raiz);
    var frase = norm(q).trim();
    var exacta = claveExacta(q), ce = conceptoExacto(q);
    var normas = {}, arts = [], conc = [];
    function poner(x, s, por) {
      var k = x[0];
      if (!normas[k] || normas[k].s < s) normas[k] = { x: x, s: s, por: por || (normas[k] && normas[k].por) || null };
    }
    /* 1. normas por su número, su nombre, los apartados de su índice o su texto */
    d.n.forEach(function (x, i) {
      if (marco && x[3] !== marco) return;
      if (exacta && x[0] === exacta) return poner(x, 1000);
      if (!toks.length) return;
      if (contiene(d.nn[i], toks)) return poner(x, 300 + x[5] / 100);
      if (exacta) {   /* «NIC 16»: solo las normas que la mencionan tal cual en su índice */
        if (d.nh[i].indexOf(frase) >= 0) poner(x, 150, { ap: (x[6] || "").split(" · ").filter(function (a) { return norm(a).indexOf(frase) >= 0; }).slice(0, 3) });
        return;
      }
      var apart = (x[6] || "").split(" · ").filter(function (a) { var n = norm(a); return toks.some(function (t) { return n.indexOf(t) >= 0; }); });
      if (contiene(d.nn[i] + " " + d.nh[i], toks)) {
        apart.sort(function (a, b) { var na = norm(a), nb = norm(b); return toks.filter(function (t) { return nb.indexOf(t) >= 0; }).length - toks.filter(function (t) { return na.indexOf(t) >= 0; }).length; });
        return poner(x, 150 + (d.nh[i].indexOf(frase) >= 0 ? 60 : 0) + Math.min(apart.length, 10), { ap: apart.slice(0, 3) });
      }
      if (contiene(d.nb[i], toks)) poner(x, 90 + (d.nb[i].indexOf(frase) >= 0 ? 40 : 0), { tx: 1 });
    });
    if (!marco || marco === "otr") d.a.forEach(function (x, i) {
      if (!toks.length) return;
      if (contiene(d.an[i], toks)) arts.push([2, x]);
      else if (contiene(d.an[i] + " " + d.ab[i], toks)) arts.push([1, x]);
    });
    arts.sort(function (a, b) { return b[0] - a[0]; });
    var siglaExacta = null;
    if (exacta) d.n.forEach(function (x) { if (x[0] === exacta) siglaExacta = exacta; });
    /* 2. conceptos y orientaciones */
    d.c.forEach(function (x, i) {
      if (marco && x[4].indexOf(marco) < 0) return;
      var s = 0, h = d.cn[i];
      if (ce) {
        var an = x[0].split("-")[1], nu = (x[1].split("-")[1] || "").replace(/^0+/, "");
        if (an === ce.anio && nu === ce.num) s = 1000;
      }
      if (!s && siglaExacta && (" " + x[7] + " ").indexOf(" " + siglaExacta + " ") >= 0) s = 50;
      if (!s && toks.length && contiene(h, toks)) {
        s = 5;
        var tema = norm(x[2]);
        toks.forEach(function (t) { if (tema.indexOf(t) >= 0) s += 3; if (norm(x[5]).indexOf(t) >= 0) s += 2; });
        if (x[6]) s += 6;   /* las orientaciones técnicas primero: tratan el tema de forma integral */
      }
      if (s) conc.push([s + (+x[0].split("-")[1] - 2000) / 100, x]);
    });
    conc.sort(function (a, b) { return b[0] - a[0]; });
    /* 3. normas que aplican los conceptos sobre el tema (aunque el tema no esté en su nombre): las que esos conceptos
       citan bastante más que el promedio, para no traer las que se citan en todo (p. ej. el Código de Ética) */
    var otras = [];
    if (!exacta && !ce && conc.length) {
      var cuenta = {}, cuentaO = {}, base = conc, total = d.c.length;
      base.forEach(function (c) {
        (c[1][7] || "").split(" ").forEach(function (k) { if (k) cuenta[k] = (cuenta[k] || 0) + 1; });
        (c[1][8] || "").split("|").forEach(function (o) { if (o) cuentaO[o] = (cuentaO[o] || 0) + 1; });
      });
      var minimo = Math.max(2, Math.min(8, Math.round(base.length * 0.02)));
      Object.keys(cuenta).forEach(function (k) {
        var i = d.pos[k]; if (i === undefined || cuenta[k] < minimo) return;
        var realce = (cuenta[k] / base.length) / ((d.gl[k] || 1) / total);
        if (realce < 2) return;
        var x = d.n[i]; if (marco && x[3] !== marco) return;
        poner(x, 20 + Math.min(cuenta[k], 60) + Math.min(realce, 40) / 4, { cc: cuenta[k] });
      });
      otras = Object.keys(cuentaO).filter(function (o) { return cuentaO[o] >= minimo; })
        .sort(function (a, b) { return cuentaO[b] - cuentaO[a]; }).slice(0, 6).map(function (o) { return [o, cuentaO[o]]; });
    }
    var ln = Object.keys(normas).map(function (k) { return normas[k]; }).sort(function (a, b) { return b.s - a.s; });
    return { normas: ln, arts: arts.map(function (x) { return x[1]; }), conc: conc.map(function (x) { return x[1]; }), otras: otras };
  }

  var enPagina = /\/mtc\/(index\.html)?$/.test(location.pathname);
  var marcoSel = "", verNormas = false;
  /* fragmento del texto del artículo alrededor de la primera coincidencia */
  function fragmento(t, q) {
    if (!t) return "";
    var toks = norm(q).split(/[^a-z0-9.]+/).filter(function (x) { return x && !STOP[x]; }).map(raiz), nt = norm(t), p = -1;
    toks.some(function (x) { p = nt.indexOf(x); return p >= 0; });
    if (p < 0) return "";
    var a = Math.max(0, p - 70), b = Math.min(t.length, p + 130);
    return '<span class="mtc-motivo">' + (a ? "…" : "") + esc(t.slice(a, b)) + (b < t.length ? "…" : "") + "</span>";
  }
  function pintar(caja, r, q, tope) {
    if (!q) { caja.innerHTML = ""; return; }
    var h = "";
    if (r.normas.length) {
      var topeN = enPagina ? 15 : 6;
      h += '<h3 class="mtc-res-t">Normas del marco técnico <span class="cuenta">' + r.normas.length + "</span></h3><ul class=\"mtc-res-n\">" + r.normas.slice(0, verNormas ? 999 : topeN).map(function (o) {
        var x = o.x, e = EST[x[4]] || EST.v, por = o.por || {};
        var motivo = por.ap && por.ap.length ? '<span class="mtc-motivo">Apartados: ' + esc(por.ap.join(" · ")) + "</span>"
          : por.tx ? '<span class="mtc-motivo">El tema aparece en el texto de la norma</span>'
          : por.cc ? '<span class="mtc-motivo">La aplican ' + por.cc + " de los conceptos del CTCP sobre «" + esc(q) + "»</span>" : "";
        return '<li><a href="' + P + "mtc/norma/" + x[0] + '.html"><span class="badge badge-mtc">' + esc(ETQ[x[3]] || "") + "</span> <b>" + esc(x[1]) + "</b> " + esc(x[2]) +
          ' <span class="est est-' + e[1] + '">' + e[0] + "</span>" + (x[5] ? ' <small>' + x[5] + " conceptos</small>" : "") + motivo + "</a></li>";
      }).join("") + "</ul>";
      if (!verNormas && r.normas.length > topeN) h += '<p><button type="button" class="btn btn-sec mtc-mas-n">Ver las ' + r.normas.length + " normas</button></p>";
    }
    if (r.otras && r.otras.length) h += '<p class="mtc-otras-normas">Otras normas que citan los conceptos sobre «' + esc(q) + '»: ' +
      r.otras.map(function (o) { return '<span class="chip-c chip-mtc">' + esc(o[0]) + " <small>" + o[1] + "</small></span>"; }).join(" ") + "</p>";
    if (r.arts.length) h += '<h3 class="mtc-res-t">Artículos <span class="cuenta">' + r.arts.length + "</span></h3><ul class=\"mtc-res-n\">" + r.arts.slice(0, 8).map(function (x) {
      return '<li><a href="' + P + "mtc/" + (x[0] === "l1314" ? "ley-1314" : "dur-2420") + ".html#a-" + x[1] + '"><b>' + (x[0] === "l1314" ? "Ley 1314" : "DUR 2420") + " art. " + esc(x[1]) + "</b> " + esc(x[2]) + fragmento(x[3], q) + "</a></li>";
    }).join("") + "</ul>";
    if (r.conc.length) {
      h += '<h3 class="mtc-res-t">Conceptos y orientaciones del CTCP <span class="cuenta">' + r.conc.length + "</span></h3><ol class=\"mtc-res-c\">" + r.conc.slice(0, tope).map(function (x) {
        var rot = x[6] ? x[1] : "Concepto " + x[1];
        return '<li><a class="ref" data-ref="' + x[0] + '" href="' + P + "index.html?ver=" + x[0] + '"><span class="badge badge-ctcp">CTCP</span> <b>' + esc(rot) + "</b> " + esc(x[2]) + "</a>" +
          (x[3] ? '<p class="mtc-tesis">' + esc(x[3]) + (x[3].length >= 170 ? "…" : "") + "</p>" : "") + (x[5] ? '<p class="mtc-otras">' + esc(x[5]) + "</p>" : "") + "</li>";
      }).join("") + "</ol>";
      if (r.conc.length > tope) h += enPagina ? '<p><button type="button" class="btn btn-sec mtc-mas" data-tope="' + (tope + 40) + '">Ver más resultados (' + (r.conc.length - tope) + ")</button></p>"
        : '<p><a class="btn btn-sec" href="' + P + "mtc/index.html?q=" + encodeURIComponent(q) + (marcoSel ? "&m=" + marcoSel : "") + '">Ver los ' + r.conc.length + " resultados en el buscador del marco técnico</a></p>";
    }
    if (!h) h = '<p class="mtc-vacio">Sin resultados para «' + esc(q) + '». Pruebe con el número de la norma (NIC 16, sección 29, NIA 700), un tema o el número del concepto.</p>';
    caja.innerHTML = h;
  }

  /* la búsqueda se recuerda en la pestaña: al volver (botón Atrás) reaparecen los resultados en el mismo punto */
  var CLAVE = "mtc-busqueda:" + location.pathname;
  function leerEstado() { try { return JSON.parse(sessionStorage.getItem(CLAVE) || "null"); } catch (e) { return null; } }
  function guardarEstado(o) { try { if (o) sessionStorage.setItem(CLAVE, JSON.stringify(o)); else sessionStorage.removeItem(CLAVE); } catch (e) { /* sin almacenamiento */ } }

  $$("form.mtc-busca").forEach(function (f) {
    var inp = $("input[type=search]", f), caja = $(".mtc-res", f), t = null, tope0 = enPagina ? 40 : 8, tope = tope0;
    var marco = function () { var r = $("input[name=m]:checked", f); return r ? r.value : ""; };
    function correr(despues) {
      var q = inp.value.trim();
      if (!q) { caja.innerHTML = ""; guardarEstado(null); return; }
      marcoSel = marco();
      guardarEstado({ q: q, m: marcoSel, tope: tope, vn: verNormas });
      if (enPagina && window.history.replaceState) {
        var u = new URL(location.href); u.searchParams.set("q", q);
        if (marcoSel) u.searchParams.set("m", marcoSel); else u.searchParams.delete("m");
        history.replaceState(history.state, "", u.pathname + u.search + u.hash);
      }
      cargar().then(function (d) { pintar(caja, buscar(d, q, marcoSel), q, tope); if (despues) despues(); });
    }
    inp.addEventListener("input", function () { tope = tope0; verNormas = false; clearTimeout(t); t = setTimeout(correr, 180); });
    inp.addEventListener("focus", function () { cargar(); });
    $$("input[name=m]", f).forEach(function (r) { r.addEventListener("change", function () { correr(); }); });
    f.addEventListener("submit", function (e) { e.preventDefault(); correr(); });
    caja.addEventListener("click", function (e) {
      var b = e.target.closest(".mtc-mas"); if (b) { tope = +b.getAttribute("data-tope"); correr(); return; }
      if (e.target.closest(".mtc-mas-n")) { verNormas = true; correr(); return; }
    });
    /* estado inicial: parámetros de la dirección (buscador) o la búsqueda recordada al volver */
    var nav = (window.performance && performance.getEntriesByType && performance.getEntriesByType("navigation")[0]) || {};
    var volviendo = nav.type === "back_forward";
    var st = volviendo ? leerEstado() : null, qs = new URLSearchParams(location.search);
    if (!volviendo && !enPagina) guardarEstado(null);
    if (enPagina && qs.get("q")) { st = Object.assign({}, st && st.q === qs.get("q") ? st : {}, { q: qs.get("q"), m: qs.get("m") || "" }); }
    if (st && st.q) {
      inp.value = st.q; tope = st.tope || tope0; verNormas = !!st.vn;
      var r = $('input[name=m][value="' + (st.m || "") + '"]', f); if (r) r.checked = true;
      var y = st.y, tocado = false;
      if (typeof y === "number" && "scrollRestoration" in history) history.scrollRestoration = "manual";
      ["wheel", "touchstart", "keydown", "mousedown"].forEach(function (ev) { window.addEventListener(ev, function () { tocado = true; }, { once: true, passive: true }); });
      var reubicar = function () {
        if (tocado) return;
        if (typeof y === "number") window.scrollTo(0, y);
        else if (!enPagina) { var sec = f.closest("section"); if (sec) sec.scrollIntoView(); }
      };
      correr(function () {
        reubicar();
        /* el resto de la portada (avisos, destacados) termina de cargar después: se vuelve a ubicar */
        window.addEventListener("load", reubicar, { once: true });
        setTimeout(reubicar, 400); setTimeout(reubicar, 1200);
      });
    }
  });
  /* al salir de la página se anota dónde estaba el lector (sirve para cualquier enlace, también los de app.js) */
  window.addEventListener("pagehide", function () {
    var st = leerEstado(); if (st && st.q) { st.y = window.scrollY; guardarEstado(st); }
  });
  /* volver con la página en memoria (bfcache): los resultados siguen ahí, solo se reubica */
  window.addEventListener("pageshow", function (e) {
    if (!e.persisted) return;
    var st = leerEstado(); if (st && typeof st.y === "number") window.scrollTo(0, st.y);
  });

  /* filtros de las fichas de norma: texto y año */
  $$(".mtc-filtro").forEach(function (box) {
    var q = $(".mtc-filtro-q", box), a = $(".mtc-filtro-a", box), tabla = $(".mtc-filtro-tabla", box);
    var sec = box.closest("section") || document;
    function filtrar() {
      if (tabla) {
        var t = norm(tabla.value);
        $$("tbody tr", sec).forEach(function (tr) { tr.hidden = t && norm(tr.textContent).indexOf(t) < 0; });
        return;
      }
      var tq = norm(q ? q.value : ""), an = a ? a.value : "";
      $$("li.mtc-c", sec).forEach(function (li) {
        li.hidden = (an && li.getAttribute("data-anio") !== an) || (tq && norm(li.textContent).indexOf(tq) < 0);
      });
    }
    [q, a, tabla].forEach(function (el) { if (el) el.addEventListener("input", filtrar); });
  });

  /* expandir o contraer todas las notas de la Ley 1314 / DUR 2420 */
  document.addEventListener("click", function (e) {
    var b = e.target.closest('[data-accion="mtc-expandir"]'); if (!b) return;
    var abrir = b.getAttribute("aria-pressed") !== "true";
    $$(".mtc-doc details").forEach(function (d) { d.open = abrir; });
    b.setAttribute("aria-pressed", abrir ? "true" : "false");
    b.textContent = abrir ? "Contraer notas" : "Expandir notas";
  });
})();
