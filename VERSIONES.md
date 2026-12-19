# Las tres versiones del Estatuto concordado

| Sitio | Dirección | Qué lleva | Quién entra |
|---|---|---|---|
| **Premium** (Tribudata.co) | estatuto.tribudata.co | Su versión propia (`contenido/`) del ET, el DUR 1625 y la Res. 227; recorrido de reformas, gráficas, reglamentación, remite/citado, conceptos DIAN, sentencias del Consejo de Estado, conceptos CTCP y sus páginas de leyes y decretos | Usuarios con plan `premium` en Supabase |
| **Gratuita** (E&P) | estatuto.estudioypracticataci.com | Su versión propia del ET y el DUR 1625 con la concordancia entre los dos; bitácora sin enlaces | Todos los registrados |
| **Completa** (privada) | la que usted elija, tras Cloudflare Access | El normograma DIAN tal como llega cada día, con todas sus notas, y el reporte de diferencias | Solo usted |

Las dos públicas comparten la base de usuarios de Supabase. Al ingresar o registrarse, cada usuario queda en la versión de su plan,
en la misma página que estaba consultando.

## Cómo llega un cambio del normograma a su versión

1. La sincronización (6:23 a. m. y 6:23 p. m.) trae el texto oficial. Su versión **no cambia sola**.
2. Si cambió el texto de algún artículo, le llega un aviso **solo a usted** (correo y/o Telegram privado) con la lista.
3. El detalle está en el sitio privado: franja amarilla arriba → «N artículos con diferencias» (`privado/diferencias.html`).
4. Para llevarlo a su versión: GitHub → **Actions → «Aplicar cambios a la versión propia» → Run workflow**, con los artículos
   (`240, dur:1.2.1.1.2, r227:1.1.1.4`) o `todos`. También en su equipo: `python scripts/aplicar_cambio.py 240`.
5. Al aplicarlo se publica en las dos versiones y queda en la bitácora; el correo y Telegram lo anuncian en la corrida de la tarde.

Si usted ya había editado ese artículo a mano, no se sobrescribe: el texto oficial nuevo queda al lado en
`contenido/<doc>/<n>.oficial.md` para que combine los dos; después ejecute el flujo con la casilla «registrar».

## Su contenido propio

- `contenido/et/`, `contenido/dur/`, `contenido/r227/`: un archivo por artículo. Puede editarlos (HTML o Markdown).
- `contenido/formulas/`: las fórmulas, tablas y gráficas que en el normograma son imágenes, transcritas como texto propio.
- `contenido/normas/`: sus páginas de leyes, decretos y resoluciones (ver `contenido/normas/_LEEME.md`).
- `contenido/anotaciones/`: las siete secciones propias del menú «Referencias y anotaciones» de cada artículo
  (Comentarios y Definiciones, Ilustraciones, … Notas del Autor). Ver `contenido/anotaciones/_LEEME.md`.

**Menú del final de cada artículo.** En las dos versiones: Sentencias del Consejo de Estado, Conceptos y Oficios DIAN,
DUR 1625, Resolución 227, Concordancia Contable (conceptos del CTCP) y sus siete secciones propias. En la gratuita
solo se abre la concordancia con el DUR 1625; las demás muestran «Disponible en la Versión Premium».

**Gráficas de tarifas.** Además del 240 y la UVT (868), los artículos 188, 240-1, 242-1, 245, 247, 313, 314, 316, 408,
468 y 872 tienen su recorrido de tarifa por año gravable. Las series están en `scripts/diseno.py` (`TARIFAS_HIST`):
cuando una ley cambie una tarifa, se agrega un punto a la serie. La tabla de la UVT toma sola el valor del año
siguiente cuando la DIAN sustituye el artículo 1.2.1 de la Resolución 227.

## Puesta en marcha (en este orden)

**1. Subir el código.** GitHub Desktop: Pull → Commit → Push. Mientras no haga el paso 4, el sitio sigue publicándose
en GitHub Pages como hoy.

**2. Marcar a los usuarios premium** (Supabase → SQL Editor). Un correo:
```sql
insert into public.planes (usuario, plan)
select id, 'premium' from auth.users where email = 'correo@ejemplo.com'
on conflict (usuario) do update set plan = 'premium', vence = null, actualizado = now();
```
Todos los registrados hasta hoy:
```sql
insert into public.planes (usuario, plan)
select id, 'premium' from auth.users where created_at < '2026-12-16'
on conflict (usuario) do update set plan = 'premium', vence = null, actualizado = now();
```
Para quitarlo: `update public.planes set plan = 'gratis' where usuario = (select id from auth.users where email = '...');`

**2b. Ciudad y país en el registro** (Supabase → SQL Editor, una vez):
```sql
alter table public.perfiles add column if not exists ciudad text check (ciudad is null or char_length(ciudad) between 2 and 120);
alter table public.perfiles add column if not exists pais   text check (pais is null or char_length(pais) between 2 and 60);
```
Mientras no lo ejecute, el registro sigue funcionando y solo no se guardan esos dos datos. Si quiere verlos en la vista
`registrados`, vuelva a ejecutar `supabase/esquema.sql` completo.

**3. Cloudflare.** Cree la cuenta (plan Free). Copie el **Account ID** (panel derecho de «Workers & Pages») y cree un
**API Token** (My Profile → API Tokens → Create Token → plantilla personalizada con el permiso *Account → Cloudflare Pages → Edit*).

**4. GitHub → Settings → Secrets and variables → Actions.**
- Secretos: `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `AVISO_DUENO_CORREO` (su correo) y, si quiere el aviso por
  Telegram, `AVISO_DUENO_TELEGRAM` (el chat_id de su chat privado con el bot).
- Variables: `DESTINO` = `cloudflare` y `URL_PRIVADO` = la dirección del sitio privado (al principio
  `https://estatuto-privado.pages.dev/`).
- Luego Actions → «Actualizar y publicar» → Run workflow. Se crean y publican los tres proyectos en Cloudflare Pages:
  `estatuto-tribudata`, `estatuto-ep` y `estatuto-privado` (direcciones `*.pages.dev`).

**5. Cerrar el sitio privado.** Cloudflare → Zero Trust → Access → Applications → Add → Self-hosted: dominio
`estatuto-privado.pages.dev` (y `*.estatuto-privado.pages.dev`), política *Allow* con su correo. Es gratis hasta 50 usuarios.

**6. Dominios.** En cada proyecto de Pages → Custom domains:
`estatuto-tribudata` → `estatuto.tribudata.co` y `estatuto-ep` → `estatuto.estudioypracticataci.com`. Cloudflare le indica
el CNAME que debe crear en el DNS de cada dominio. Antes, en GitHub → Settings → Pages, quite el dominio personalizado.

**7. Supabase → Authentication → URL Configuration → Redirect URLs:** agregue
`https://estatuto.estudioypracticataci.com/**` (la de Tribudata ya está).

**8. Repositorio privado.** GitHub → Settings → General → Change visibility → Private. Desactive GitHub Pages.
Con el repositorio privado, Actions descuenta minutos del plan (2.000 al mes en el plan Free).

## Límites que conviene saber

- **El acceso premium se controla en el navegador.** Sirve para ordenar a los usuarios mientras nadie paga, pero las páginas
  siguen siendo archivos públicos: alguien con conocimientos técnicos podría leerlas sin ingresar. Cuando empiece a cobrar,
  el paso siguiente es verificar la sesión en Cloudflare (un Worker que revise el token de Supabase) antes de servir cada página.
- La política de tratamiento de datos de la versión gratuita nombra a Tribudata.co como responsable, porque la base de
  usuarios es la misma. Si E&P debe figurar como responsable o encargado, hay que ajustar ese texto.
- Cloudflare Pages Free: 20.000 archivos por sitio y 25 MiB por archivo. Hoy: premium unos 8.600 archivos, gratuita 3.500,
  completa 8.900; el archivo más grande pesa 13,6 MB.
