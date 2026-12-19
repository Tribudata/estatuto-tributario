# Páginas propias de leyes, decretos y resoluciones

Cada archivo de esta carpeta es una página de la versión premium (`normas/<nombre>.html`). Los archivos que empiezan
por `_` (como este) no se publican.

**Nombre del archivo:** `<tipo>-<número>-<año>.md`, por ejemplo `ley-2277-2022.md`, `decreto-1625-2016.md`,
`resolucion-227-2025.md`. Con ese nombre, cada «Ley 2277 de 2022» que aparezca en el recorrido de un artículo
queda enlazada a su página.

**Encabezado** (entre las dos líneas `---`):

```
---
titulo: "Ley 2277 de 2022 — Reforma tributaria para la igualdad y la justicia social"
tipo: ley
numero: "2277"
anio: "2022"
fecha: "13 de diciembre de 2022"
epigrafe: "Por medio de la cual se adopta una reforma tributaria para la igualdad y la justicia social"
enlace_oficial: "https://..."
---
```

**Cuerpo:** su texto en Markdown o en HTML (resumen, artículos que modifica, comentarios). Escríbalo con sus
palabras; si cita el texto de la norma, cite solo la parte necesaria.

Al hacer Push, la página aparece en el menú «Leyes y decretos» y en el pie del sitio.
