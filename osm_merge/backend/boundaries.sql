CREATE TYPE public.btype AS ENUM (
    'National Forest',
    'National Park',
    'State Forest',
    'State Park',
    'State Wildlife Area',
    'BLM',
    'Wilderness',
    'Monument',
    'Country'
    'County',
    'Town',
    'Subdivision'
);

CREATE TABLE public.boundary (
    name text,
    region text,
    subregion text,
    type public.btype,
    geom public.geometry(MultiPolygon,4326),
    metadata JSONB
)
WITH (autovacuum_enabled='false');
