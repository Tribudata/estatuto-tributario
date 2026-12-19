"""
Lleva a la copia propia (contenido/) los cambios del texto oficial que muestra el reporte de diferencias.

Uso:
  python scripts/aplicar_cambio.py --listar                 artículos con diferencias pendientes
  python scripts/aplicar_cambio.py 240 dur:1.6.1.13.2.11    aplica esos artículos
  python scripts/aplicar_cambio.py --todos                  aplica todos los pendientes
  python scripts/aplicar_cambio.py --registrar 240          anuncia como novedad una edición que usted hizo a mano en contenido/

Formas de nombrar un artículo: 240 o et:240 (Estatuto), dur:1.2.1.1.2 (DUR 1625), r227:1.1.1.4 (Resolución 227),
o el id completo (art-240, dur-1.2.1.1.2, r227-1.1.1.4).

Si usted ya había editado su versión del artículo, no se sobrescribe: el texto oficial nuevo queda al lado, en
contenido/<doc>/<n>.oficial.md, para que combine los dos a mano; después ejecute --registrar con ese artículo.
Cada cambio aplicado queda en data/cambios_propios.json: la próxima publicación lo muestra en la bitácora y lo anuncia
por correo y Telegram.
"""
import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import contenido as C  # noqa: E402
from documentos import DOCUMENTOS  # noqa: E402

PREF = {d: DOCUMENTOS[d]["prefijo"] for d in C.DOCS_PROPIOS}


def cargar_docs():
    return {d: json.loads((RAIZ / "data" / DOCUMENTOS[d]["json"]).read_text(encoding="utf-8")) for d in C.DOCS_PROPIOS}


def a_id(x: str) -> str:
    x = x.strip()
    if ":" in x:
        d, n = x.split(":", 1)
        return PREF[d.lower()] + n
    if any(x.startswith(p) for p in PREF.values()):
        return x
    return PREF["et"] + x


def ruta_propia(aid: str) -> Path:
    d = next(k for k, p in PREF.items() if aid.startswith(p))
    return C.CONT / d / f"{aid[len(PREF[d]):]}.md"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("articulos", nargs="*")
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--todos", action="store_true")
    ap.add_argument("--registrar", action="store_true", help="anunciar una edición manual ya hecha en contenido/")
    a = ap.parse_args()
    docs = cargar_docs()
    pend = {x["id"]: x for x in C.diferencias(docs, PREF)}
    if a.listar or not (a.articulos or a.todos):
        if not pend:
            print("Su versión está al día: no hay diferencias con el texto oficial.")
        for x in pend.values():
            print(f'{x["estado"]:<10} {x["doc"]}:{x["numero"]:<16} {x["epigrafe"][:70]}')
        return
    ids = list(pend) if a.todos else [a_id(x) for x in a.articulos]
    por_id = {art["id"]: (d, art) for d, v in docs.items() for art in v["articulos"]}
    for aid in ids:
        destino = ruta_propia(aid)
        doc = next(k for k, p in PREF.items() if aid.startswith(p))
        base = C.cargar_base(doc)
        antes = C.leer_md(destino)[1] if destino.exists() else ""
        if a.registrar:
            if not destino.exists():
                print(f"{aid}: no existe {destino.relative_to(RAIZ)}")
                continue
            fecha = C.registrar_cambio(aid, "modificados", base.get(aid, ""), antes)
            lado = destino.with_suffix(".oficial.md")
            if lado.exists():
                lado.unlink()
            print(f"{aid}: edición registrada como novedad ({fecha})")
            continue
        x = pend.get(aid)
        if not x:
            print(f"{aid}: sin diferencias pendientes")
            continue
        if x["estado"] == "retirado":
            if destino.exists():
                (C.CONT / "_retirados").mkdir(parents=True, exist_ok=True)
                destino.rename(C.CONT / "_retirados" / f"{doc}-{destino.name}")
            base.pop(aid, None)
            C.guardar_base(doc, base)
            C.registrar_cambio(aid, "eliminados", antes, "")
            print(f"{aid}: retirado de su versión (copia en contenido/_retirados/)")
            continue
        _d, art = por_id[aid]
        if x["estado"] == "nuevo" or C.huella(antes) == C.huella(x["base"]):
            C.escribir_articulo(doc, PREF[doc], art, x["oficial"])
            base[aid] = x["oficial"]
            C.guardar_base(doc, base)
            C.registrar_cambio(aid, "nuevos" if x["estado"] == "nuevo" else "modificados", antes, x["oficial"])
            print(f"{aid}: aplicado")
        else:
            lado = destino.with_suffix(".oficial.md")
            lado.write_text(f'---\nid: {aid}\nnota: "texto oficial nuevo; combínelo con su versión y ejecute --registrar {aid}"\n---\n{x["oficial"]}\n',
                            encoding="utf-8")
            base[aid] = x["oficial"]
            C.guardar_base(doc, base)
            print(f"{aid}: usted ya había editado este artículo; el texto oficial nuevo quedó en {lado.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
