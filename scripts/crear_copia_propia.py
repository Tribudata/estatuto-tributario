"""Crea (una sola vez) la copia propia del texto en contenido/ a partir de la última sincronización con el normograma.
No sobrescribe archivos existentes; use --forzar solo si quiere rehacer la copia desde cero (pierde sus ediciones)."""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import contenido as C  # noqa: E402
from documentos import DOCUMENTOS  # noqa: E402

docs = {d: json.loads((RAIZ / "data" / DOCUMENTOS[d]["json"]).read_text(encoding="utf-8")) for d in C.DOCS_PROPIOS}
n = C.crear_copia_base(docs, {d: DOCUMENTOS[d]["prefijo"] for d in C.DOCS_PROPIOS}, forzar="--forzar" in sys.argv)
print("Artículos escritos en contenido/:", n)
