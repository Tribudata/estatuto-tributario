"""Qué cambió en un artículo entre dos versiones del normograma: texto (palabra a palabra) y notas de los desplegables.

La usan scripts/actualizar.py (cada vez que el normograma cambia) y la reconstrucción de la bitácora. El resultado se
guarda en data/cambios_detalle/<AAAAMMDD-HHMM>.json y la bitácora del sitio lo muestra al pulsar (+) junto al artículo.
"""
from __future__ import annotations

import re
from collections import Counter
from difflib import SequenceMatcher

CONTEXTO = 10          # palabras que se conservan alrededor de cada cambio
MAX_TEXTO = 6000       # caracteres máximos del fragmento de texto por artículo
RE_SECCION = re.compile(r"\[([^\]\n]{3,60})\]")


def slug_fecha(fecha: str) -> str:
    """'2026-11-25 22:46' -> '20261125-2246' (nombre del archivo de detalle de esa actualización)."""
    return re.sub(r"\D", "", fecha[:10]) + "-" + re.sub(r"\D", "", fecha[11:16])


def diff_texto(a: str, b: str):
    """Lista de fragmentos [op, texto] con op en '=', '-', '+', '…' (solo el contexto cercano a cada cambio)."""
    ta, tb = [w + " " for w in (a or "").split()], [w + " " for w in (b or "").split()]
    if ta == tb:                      # solo cambiaron espacios o saltos de línea
        return None
    sm = SequenceMatcher(None, ta, tb, autojunk=False)
    ops = sm.get_opcodes()
    out = []
    for k, (op, i1, i2, j1, j2) in enumerate(ops):
        if op == "equal":
            pal = ta[i1:i2]
            ini, fin = k == 0, k == len(ops) - 1
            if ini and fin:
                continue
            if ini:
                if len(pal) > CONTEXTO:
                    out.append(["…", ""])
                out.append(["=", "".join(pal[-CONTEXTO:])])
            elif fin:
                out.append(["=", "".join(pal[:CONTEXTO])])
                if len(pal) > CONTEXTO:
                    out.append(["…", ""])
            elif len(pal) > 2 * CONTEXTO:
                out += [["=", "".join(pal[:CONTEXTO])], ["…", ""], ["=", "".join(pal[-CONTEXTO:])]]
            else:
                out.append(["=", "".join(pal)])
        else:
            if op in ("delete", "replace"):
                out.append(["-", "".join(ta[i1:i2])])
            if op in ("insert", "replace"):
                out.append(["+", "".join(tb[j1:j2])])
    total, recorte = 0, []
    for f in out:
        total += len(f[1])
        if total > MAX_TEXTO:
            recorte.append(["…", ""])
            break
        recorte.append(f)
    return recorte or None


def items_notas(texto: str) -> list[tuple[str, str]]:
    """Separa las notas de los desplegables en (sección, elemento)."""
    out, sec = [], ""
    partes = RE_SECCION.split(texto or "")
    # partes = [antes, sec1, contenido1, sec2, contenido2, ...]
    for idx, p in enumerate(partes):
        if idx % 2 == 1:
            sec = p.strip()
            continue
        for linea in p.split("\n"):
            x = re.sub(r"^\s*[-–•]\s*", "", linea).strip()
            x = re.sub(r"\s+", " ", x)
            if len(x) > 3:
                out.append((sec, x))
    return out


def diff_notas(a: str, b: str):
    ca, cb = Counter(items_notas(a)), Counter(items_notas(b))
    agregadas = [[s, x] for (s, x), n in (cb - ca).items() for _ in range(n)]
    retiradas = [[s, x] for (s, x), n in (ca - cb).items() for _ in range(n)]
    if not agregadas and not retiradas:
        return None
    return {"agregadas": agregadas[:60], "retiradas": retiradas[:60]}


def diferencia_articulo(viejo: dict, nuevo: dict) -> dict:
    """{'texto': [...] | None, 'notas': {...} | None}. Si ambos son None, el cambio fue de formato o enlaces."""
    d = {}
    t = diff_texto(viejo.get("texto", ""), nuevo.get("texto", ""))
    if t:
        d["texto"] = t
    n = diff_notas(viejo.get("anotaciones", ""), nuevo.get("anotaciones", ""))
    if n:
        d["notas"] = n
    if viejo.get("derogado") != nuevo.get("derogado"):
        d["derogado"] = bool(nuevo.get("derogado"))
    return d
