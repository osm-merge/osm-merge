# DB Extract

This is a simple utility to make data extracts from a postgres
database containing OpenStreetMap data. This is focused on creating a
data extract that can be used for conflation. Note that once converted
to GeoJson it can't be imported back into OpenStreetMap, but often is
used as an input for other mapping purposes.

## Input File

This uses the osm-rawdata Python module's importer program to populate
the database with OSM data. This uses a modifed OSM database schema
designed for analysis instead of feature editing. You can download OSM
data from [Geofabrik](http://download.geofabrik.de/north-america.html).

## Output Files

Dbextract can output a GeoJson or a OSM XML output file. Currently the
OSM XML output file only contains __ways__, so no data is visible. To
get the nodes, in JOSM execute *File->update data* and they'll be
visible. This also goes let you update existing OSM data, which may be
the output of conflation. The GeoJson output doesn't have this issue,
but of course can't be used to update an OSM other than using cut &
paste.

## Usage

The boundary file needs to be an actual GeoJson FeatureCollection, and
not just a MultiPolygon. This is a base class for use by other
programs, but it does support a few command line options useful for
debugging this module during devlopment. Running standalone, it is
useful for dumping map daga from postgres into GeoJson for the 3 types
of features we're interested in. Namely, addresses of buildings,
building footprints, and highways.

To generate an OSM XML data file for a small AOI, do this:

	dbextract.py -v -b Dixie_Task_1.geojson -u localhost/uri -o out.osm

To generate an GeoJson data file from the entire database, do this:

	dbextract.py -v -u localhost/uri -o out.geojson

```
usage: dbextract.py [-h] [-v [VERBOSE]] [-b BOUNDARY] [-o OUTFILE] [-u URI] [-t {building,address,highway}] [-s SQL]

Query a DB and output to OSM XML format

options:
  -h, --help              show this help message and exit
  -v, --verbose [VERBOSE] verbose output
  -b, --boundary BOUNDARY Optional boundary to clip the data
  -o, --outfile OUTFILE   The output file
  -u, --uri URI           Database URI
  -s, --sql SQL           Custom SQL Query
  -t, --type {building,address,highway} Type of data to extract
```
