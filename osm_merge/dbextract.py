#!/usr/bin/python3

# Copyright (c) 2025, 2026 OpenStreetMap US
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as
# published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import csv
import json
import logging
import os
import re
import sys
import argparse
from sys import argv
from pathlib import Path
import geojson
from geojson import Feature, FeatureCollection, GeometryCollection, LineString, MultiPolygon, Polygon, load
import re
from geomet import wkt
# from geojson import Point, Feature, FeatureCollection, LineString
from shapely.geometry import LineString, shape, Polygon
# from shapely.geometry.polygon import Polygon
import shapely
import psycopg2
from osm_merge.osmfile import OsmFile
from datetime import datetime
from tqdm import tqdm
import tqdm.asyncio
import fiona


# Instantiate logger
log = logging.getLogger(__name__)

import osm_merge as om
rootdir = om.__path__[0]

class DBExtract(object):
    def __init__(self,
                uri: str,
                ) -> DBExtract:
        """
        Initialize the database connection

        Args:
            database (str): The database to use

        Returns:
            DBExtract: An instance of this class
        """
        self.curs = None
        self.db = None
        self.tags= ["osm_id", "uid", "user", "version", "changeset", "timestamp", "tags"]
        if uri:
            if uri.find('/') >= 0:
                host = uri.split('/')[0]
                db = uri.split('/')[1]
            else:
                host = "localhost"
                db = uri
            try:
                pargs = f"dbname={db}"
                if host != "localhost":
                    pargs+= f" host={host}"
                self.db = psycopg2.connect(pargs)
                self.curs = self.db.cursor()
                self.db.autocommit = True
                log.info(f"Connected to database {db} on {host}")
            except Exception as e:
                log.error(f"Couldn't connect to database: {e}")

    def create_temp_table (self,
                          aoi: MultiPolygon,
                          tag: str = "highway",
                          table: str = "ways_line",
                          name: str = "temp",
                    ) -> bool:
        """
        Filter the data by a multi-polygon to reduce the size.

        Args:
            aoi (MultiPolygon): The boundary geometry
            name (str): The name of the temporary table

        Returns:
            (bool): Whether the table was populated with data
        """

        log.warning(f"Dropping table {name}, all data will be deleted!")
        sql = f"DROP TABLE IF EXISTS {name};"
        # # print(sql)
        self.curs.execute(sql, ("auto-committed",))
        if "coordinates" in aoi:
            if aoi["type"] == 'FeatureCollection':
                foo = wkt.dumps(aoi["features"][0]["geometry"])
                sql = f"SELECT {str(self.tags)[2:-2].replace("'","")}, ST_AsText(geom) AS geom INTO {name} FROM {table} WHERE tags->>'{tag}' IS NOT NULL AND ST_CONTAINS(ST_GeomFromEWKT('SRID=4326;{foo}'), geom)" # '
                print(sql)
                self.curs.execute(sql)
                log.debug(f"Created temporary table {name}")
                for index in range(1, len(aoi["features"])):
                    foo = wkt.dumps(aoi["features"][index]["geometry"])
                    sql = f"INSERT INTO {name} VALUES (geom, tags) FROM {table} WHERE tags->>'{tag}' IS NOT NULL AND ST_CONTAINS(ST_GeomFromEWKT('SRID=4326;{foo}'), geom)"
                    print(sql)
                    self.curs.execute(sql)
                    # Addresses may be a node, or part of the building way
                    if tag == "addr:street":
                        sql = f"INSERT INTO {name} VALUES (geom, tags) FROM ways_poly WHERE tags->>'{tag}' IS NOT NULL AND ST_CONTAINS(ST_GeomFromEWKT('SRID=4326;{foo}'), geom)"
                        print(sql)
                        self.curs.execute(sql)
                    log.debug(f"Created temporary table {name}")
            elif aoi["type"] == 'MultiPolygon':
                foo = wkt.dumps(aoi["coordinates"][0])
                sql = f"SELECT tags, geom INTO {name} FROM {table} WHERE tags->>'{tag}' IS NOT NULL AND ST_CONTAINS(ST_GeomFromEWKT('SRID=4326;{foo}'), geom)"
                # print(sql)
                self.curs.execute(sql)

                for index in range(1, len(aoi["coordinates"])):
                    foo = wkt.dumps(aoi["coordinates"][index])
                    sql = f"INSERT INTO {name} VALUES (geom, tags) FROM {table} WHERE tags->>'{tag}' IS NOT NULL AND ST_CONTAINS(ST_GeomFromEWKT('SRID=4326;{foo}'), geom)"
                    # print(sql)
                    self.curs.execute(sql)
                log.debug(f"Created temporary table {name}")
        else:
            # By default, get all the highways
            sql = f"SELECT {str(self.tags)[2:-2].replace("'","")}, ST_AsText(geom) AS geom INTO {name} FROM {table} WHERE tags->>'{tag}' IS NOT NULL;"
            print(sql)
            # sql = f"SELECT tags, geom INTO {name} FROM {table} WHERE tags->>'{tag}' IS NOT NULL"
            print(sql)
            self.curs.execute(sql)
            # Addresses may be a node, or part of the building way
            if tag == "addr:street":
                sql = f"INSERT INTO {name} SELECT {str(tags)[2:-2].replace("'","")}, ST_AsText(ST_Centroid(geom)) AS geom  FROM ways_poly WHERE tags->>'{tag}' IS NOT NULL"
                print(sql)
                self.curs.execute(sql)

        return True

    def filter_rows(self,
                    rows: list,
                    strip_refs: bool = False,
                    ) -> list:
        """
        Filter the rows to create a real geometry.

        Args:
            rows (list): The rows to process

        Returns:
            (list): The filtered data
        """
        log.info(f"Filtering the query output to create real geometries")
        features = list()
        pbar = tqdm.tqdm(rows)

        for row in pbar:
            tags = self.tags
            tags.append("geom")
            data = dict(zip(self.tags, row))
            wkt = list(data.keys())[-1:][0]
            geom = shapely.from_wkt(data[wkt])
            del data[wkt]
            features.append(Feature(geometry=geom, properties=data))

        return features

    def execute_query(self,
                    sql: str = None,
                    table: str = "temp",
                    ) -> list:
        """
        Execute an SQL query.

        Args:
            sql (str): The SQL to execute
            view (str): Optional database view

        Returns:
            (list): The result of the SQL query
        """
        if not sql:
            log.error(f"Need to specify an SQL query!")

        newsql = f"{sql} "
        # log.debug(newsql)
        if self.higways is not None:
            self.curs.execute(newsql)
            result = self.curs.fetchall()
            return result
        return list()

    def get_vertices(self,
                    ) -> dict:
        """
        Query the database to get only rhe major highways we want to route to..

        """
        primaries = list
        sql = f"SELECT row_to_json(temp) FROM temp WHERE tags->>'highway'='primary'"
        rows = self.execute_query(sql)
        if len(rows) == 0:
            log.error(f"No data returned from the query!")

        # for name in rows["name"]:
        #     sql = f"SELECT source, target, source_osm, target_osm FROM ways WHERE name LIKE '{name}%'"
        #     self.pgrcurs.execute(sql)
        #     result = self.pgrcurs.fetchall()
        #     nodes = list()
        #     for entry in result[0]:
        #         vertex = {"source": entry[0],
        #                 "target": entry[1],
        #                 "source_osm": entry[2],
        #                 "target_osm": entry[3],
        #                 }
        #         nodes.append(vertex)

        return nodes

    def list_views(self,
                   view: str,
                   ) -> list:
        """
        List all the temp views that match a pattern.

        Args:
            view (str): The views to look for
        """
        temp_views = list()
        sql = "SELECT table_schema AS schema, table_name AS view FROM information_schema.views WHERE table_schema NOT IN ('information_schema', 'pg_catalog') ORDER BY schema ASC, view ASC;"
        self.curs.execute(sql)
        views =  self.curs.fetchall()
        pat = re.compile(f"{view}.*")
        temp_views = list()
        for entry in views:
            match = re.search(pat, entry[1])
            if match:
                temp_views.append(match.string)

        # log.debug(f"There are {len(temp_views)} temporary views in the database")
        return temp_views

def main():
    """
    This program queries a postgres database as maintained by Underpass.
    """
    choices = ["building", "address", "highway"]
    parser = argparse.ArgumentParser(description="Query a DB and output to OSM XML format")
    parser.add_argument("-v", "--verbose", nargs="?", const="0", help="verbose output")
    parser.add_argument("-b","--boundary", help='Optional boundary to clip the data')
    parser.add_argument("-o","--outfile", default='out.geojson', help='The output file')
    parser.add_argument("-u", "--uri", help="Database URI")
    parser.add_argument("-t", "--type", choices=choices, help="Type of data to extract")
    parser.add_argument("-s", "--sql", help="Custom SQL Query")

    args = parser.parse_args()

    # Need at least one operation
    if len(argv) == 1:
        parser.print_help()
        quit()

    # if verbose, dump to the terminal
    if args.verbose is not None:
        logging.basicConfig(
            level=logging.DEBUG,
            format=("%(threadName)10s - %(name)s - %(levelname)s - %(message)s"),
            datefmt="%y-%m-%d %H:%M:%S",
            stream=sys.stdout,
        )

    db = DBExtract(args.uri)
    # Make a temporary table to reduce the data size
    if args.boundary:
        with open(args.boundary, "r") as file:
            aoi = geojson.load(file)
    else:
        aoi = MultiPolygon()

    tag = None
    table = None
    if args.type == "address":
        tag = "addr:street"
        table = "nodes"
    elif args.type == "highway":
        tag = "highway"
        table = "ways_line"
    elif args.type == "building":
        tag = "building"
        table = "ways_poly"

    if tag is None:
        log.error(f"You need to specify a data type to extract!")
        parser.print_help()
        quit()
    else:
        db.create_temp_table(aoi, tag, table)

    if args.outfile:
        # Query the database for what we want
        if not args.sql:
            sql = f"SELECT * FROM temp WHERE tags->>'{tag}' IS NOT NULL"
        else:
            sql = args.sql
        rows = db.execute_query(sql)

        if len(rows) == 0:
            log.error(f"No data returned from the query!")
            quit()
        features = db.filter_rows(rows)

        path = Path(args.outfile)
        if path.suffix == ".geojson":
            log.debug(f"Writing data to GeoJson file, this make take awhile...")
            file = open(args.outfile, "w")
            geojson.dump(FeatureCollection(features), file, indent=2, default=str)
            file.close()
            log.info(f"Wrote {args.outfile}")
        elif path.suffix == ".osm":
            osm = OsmFile()
            osm.writeOSM(features, args.outfile)
            log.info(f"Wrote {args.outfile}")

if __name__ == "__main__":
    """This is just a hook so this file can be run standalone during development."""
    main()
