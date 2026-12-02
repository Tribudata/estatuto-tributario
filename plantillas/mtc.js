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
      d.an = d.a.map(function (x) { return norm((x[0] === "l1314" ? "ley 1314 articulo " : "dur 2420 decreto 2420 articulo ") + x[1] + " " + x[2]); });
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

  function buscar(d, q, marco) {
    var toks = norm(q).split(/[^a-z0-9.]+/).filter(function (t) { return t && !STOP[t]; });
    var exacta = claveExacta(q), ce = conceptoExacto(q);
    var normas = [], arts = [], conc = [];
    d.n.forEach(function (x, i) {
      if (marco && x[3] !== marco) return;
      var s = 0;
      if (exacta && x[0] === exacta) s = 1000;
      else if (toks.length && toks.every(function (t) { return d.nn[i].indexOf(t) >= 0; })) s = 10 + x[5] / 1000;
      if (s) normas.push([s, x]);
    });
    if (!marco || marco === "otr") d.a.forEach(function (x, i) {
      if (toks.length && toks.every(function (t) { return d.an[i].indexOf(t) >= 0; })) arts.push(x);
    });
    var siglaExacta = null;
    if (exacta) d.n.forEach(function (x) { if (x[0] === exacta) siglaExacta = norm(x[1]); });
    d.c.forEach(function (x, i) {
      if (marco && x[4].indexOf(marco) < 0) return;
      var s = 0, h = d.cn[i];
      if (ce) {
        var an = x[0].split("-")[1], nu = (x[1].split("-")[1] || "").replace(/^0+/, "");
        if (an === ce.anio && nu === ce.num) s = 1000;
      }
      if (!s && siglaExacta && norm(x[5]).split(" ").join(" ").indexOf(siglaExacta) >= 0) s = 50;
      if (!s && toks.length && toks.every(function (t) { return h.indexOf(t) >= 0; })) {
        s = 5;
        var tema = norm(x[2]);
        toks.forEach(function (t) { if (tema.indexOf(t) >= 0) s += 3; if (norm(x[5]).indexOf(t) >= 0) s += 2; });
        if (x[6]) s += 6;   /* las orientaciones técnicas primero: tratan el tema de forma integral */
      }
      if (s) conc.push([s + (+x[0].split("-")[1] - 2000) / 100, x]);
    });
    normas.sort(function (a, b) { return b[0] - a[0]; });
    conc.sort(function (a, b) { return b[0] - a[0]; });
    return { normas: normas.map(function (x) { return x[1]; }), arts: arts, conc: conc.map(function (x) { return x[1]; }) };
  }

  var enPagina = /\/mtc\/(index\.html)?$/.test(location.pathname);
  var marcoSel = "";
  function pintar(caja, r, q, tope) {
    if (!q) { caja.innerHTML = ""; return; }
    var h = "";
    if (r.normas.length) h += '<h3 class="mtc-res-t">Normas <span class="cuenta">' + r.normas.length + "</span></h3><ul class=\"mtc-res-n\">" + r.normas.slice(0, 10).map(function (x) {
      var e = EST[x[4]] || EST.v;
      return '<li><a href="' + P + "mtc/norma/" + x[0] + '.html"><span class="badge badge-mtc">' + esc(ETQ[x[3]] || "") + "</span> <b>" + esc(x[1]) + "</b> " + esc(x[2]) +
        ' <span class="est est-' + e[1] + '">' + e[0] + "</span>" + (x[5] ? ' <small>' + x[5] + " conceptos</small>" : "") + "</a></li>";
    }).join("") + "</ul>";
    if (r.arts.length) h += '<h3 class="mtc-res-t">Artículos <span class="cuenta">' + r.arts.length + "</span></h3><ul class=\"mtc-res-n\">" + r.arts.slice(0, 8).map(function (x) {
      return '<li><a href="' + P + "mtc/" + (x[0] === "l1314" ? "ley-1314" : "dur-2420") + ".html#a-" + x[1] + '"><b>' + (x[0] === "l1314" ? "Ley 1314" : "DUR 2420") + " art. " + esc(x[1]) + "</b> " + esc(x[2]) + "</a></li>";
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

  $$("form.mtc-busca").forEach(function (f) {
    var inp = $("input[type=search]", f), caja = $(".mtc-res", f), t = null, tope0 = enPagina ? 40 : 8, tope = tope0;
    var esPagina = enPagina;
    var marco = function () { var r = $("input[name=m]:checked", f); return r ? r.value : ""; };
    function correr() {
      var q = inp.value.trim();
      if (!q) { caja.innerHTML = ""; return; }
      marcoSel = marco();
      cargar().then(function (d) { pintar(caja, buscar(d, q, marco()), q, tope); });
    }
    inp.addEventListener("input", function () { tope = tope0; clearTimeout(t); t = setTimeout(correr, 180); });
    inp.addEventListener("focus", function () { cargar(); });
    $$("input[name=m]", f).forEach(function (r) { r.addEventListener("change", correr); });
    f.addEventListener("submit", function (e) { if (esPagina || inp.value.trim()) { e.preventDefault(); correr(); } });
    caja.addEventListener("click", function (e) {
      var b = e.target.closest(".mtc-mas"); if (!b) return;
      tope = +b.getAttribute("data-tope"); correr();
    });
    if (esPagina) {
      var qs = new URLSearchParams(location.search);
      if (qs.get("q")) { inp.value = qs.get("q"); }
      if (qs.get("m")) { var r = $('input[name=m][value="' + qs.get("m") + '"]', f); if (r) r.checked = true; }
      if (inp.value) correr();
    }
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
