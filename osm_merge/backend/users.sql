CREATE TYPE public.usertype AS ENUM (
       'ADMIN',
       'DEFAULT'
       'LEO',
       'FIRE'
);

CREATE TABLE public.users (
    id integer NOT NULL,
    type public.usertype,
    fullname text,
    login text,
    password text,
    housenumber text,
    street text,
    email text,
    phone text,
    routes public.geometry(MultiLineString,4326)[]
)
WITH (autovacuum_enabled='false');
