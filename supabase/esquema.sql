-- =====================================================================================
-- Registro gratuito del Estatuto Tributario — Tribudata.co
-- Ejecute este archivo UNA vez en Supabase: SQL Editor → New query → pegar → Run.
-- Crea las tablas de perfiles y planes con seguridad por filas (RLS): cada usuario solo
-- puede leer y escribir su propio perfil, y NADIE puede cambiarse el plan desde el navegador.
-- =====================================================================================

-- Perfil de cada usuario registrado (el correo vive en auth.users)
create table if not exists public.perfiles (
  id                    uuid primary key references auth.users (id) on delete cascade,
  nombre                text not null check (char_length(nombre) between 3 and 120),
  perfil                text not null check (perfil in ('Contador público','Abogado','Asesor o consultor tributario','Estudiante',
                                                         'Docente','Funcionario público','Empresario o emprendedor','Otro')),
  celular               text check (celular is null or celular ~ '^\+?[0-9 -]{7,20}$'),
  autoriza_datos        boolean not null check (autoriza_datos),          -- autorización Ley 1581 de 2012 (obligatoria)
  version_politica      text not null,                                    -- versión de la política que aceptó
  autoriza_fecha        timestamptz not null default now(),
  acepta_comunicaciones boolean not null default false,                   -- novedades y ofertas (opcional)
  creado                timestamptz not null default now(),
  actualizado           timestamptz not null default now()
);

alter table public.perfiles enable row level security;

drop policy if exists "perfil: leer el propio"   on public.perfiles;
drop policy if exists "perfil: crear el propio"  on public.perfiles;
drop policy if exists "perfil: editar el propio" on public.perfiles;
create policy "perfil: leer el propio"   on public.perfiles for select to authenticated using ((select auth.uid()) = id);
create policy "perfil: crear el propio"  on public.perfiles for insert to authenticated with check ((select auth.uid()) = id);
create policy "perfil: editar el propio" on public.perfiles for update to authenticated using ((select auth.uid()) = id) with check ((select auth.uid()) = id);

-- la fecha de autorización y de creación no se pueden alterar desde el navegador
create or replace function public.perfiles_sellos() returns trigger language plpgsql as $$
begin
  if tg_op = 'UPDATE' then
    new.creado := old.creado;
    new.autoriza_fecha := case when new.version_politica is distinct from old.version_politica then now() else old.autoriza_fecha end;
  else
    new.creado := now(); new.autoriza_fecha := now();
  end if;
  new.actualizado := now();
  return new;
end $$;
drop trigger if exists perfiles_sellos on public.perfiles;
create trigger perfiles_sellos before insert or update on public.perfiles for each row execute function public.perfiles_sellos();

-- Plan de cada usuario (gratis por defecto). Solo lo cambia el servidor (pagos), nunca el navegador:
-- no hay políticas de INSERT/UPDATE/DELETE, así que con la clave pública es de solo lectura y solo del propio usuario.
create table if not exists public.planes (
  usuario     uuid primary key references auth.users (id) on delete cascade,
  plan        text not null default 'gratis' check (plan in ('gratis','premium')),
  vence       timestamptz,
  referencia  text,                         -- id del pago en la pasarela (Wompi, Mercado Pago, ePayco…)
  actualizado timestamptz not null default now()
);
alter table public.planes enable row level security;
drop policy if exists "plan: leer el propio" on public.planes;
create policy "plan: leer el propio" on public.planes for select to authenticated using ((select auth.uid()) = usuario);

-- Permisos explícitos. Los proyectos de Supabase creados desde mayo de 2026 ya no exponen las tablas nuevas
-- automáticamente; sin estas líneas el navegador recibe "permission denied" (código 42501).
-- RLS sigue decidiendo QUÉ filas ve cada quien; estos permisos solo deciden QUÉ operaciones existen.
revoke all on public.perfiles from anon, authenticated;
revoke all on public.planes   from anon, authenticated;
grant select, insert, update on public.perfiles to authenticated;   -- sin DELETE: el perfil no se borra desde el navegador
grant select                 on public.planes   to authenticated;   -- solo lectura del propio plan
grant all on public.perfiles, public.planes to service_role;         -- reservado al servidor (pagos premium)

-- Vista para el administrador (solo desde el panel de Supabase): usuarios registrados con su perfil
create or replace view public.registrados with (security_invoker = true) as
  select u.email, u.created_at as registrado, u.last_sign_in_at as ultimo_ingreso,
         p.nombre, p.perfil, p.celular, p.acepta_comunicaciones, p.version_politica, coalesce(pl.plan, 'gratis') as plan
  from auth.users u left join public.perfiles p on p.id = u.id left join public.planes pl on pl.usuario = u.id;
revoke all on public.registrados from anon, authenticated;
