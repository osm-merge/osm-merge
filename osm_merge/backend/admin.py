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

import logging
import os
import re
import sys
import argparse
from sys import argv
from pathlib import Path
import psycopg2
from osm_rawdata.geofabrik import GeoFabrik, download_file
from osm_rawdata.importer import MapImporter
from osm_merge.backend.users import EgressUsers

# Instantiate logger
log = logging.getLogger(__name__)

import osm_merge as om
rootdir = om.__path__[0]

class EgressAdmin(object):
    def __init__(self,
                uri: str = None,
                    ):
        """
        """
        if uri is not None:
            self.connectDB(uri)
        self.geofabrik = GeoFabrik()
        
    def connectDB(self,
                  uri: str = "users",
                    ):
        """
        """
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

    def create_user_database (self,
                              sqldef: str = "users.sql",
                            ) -> bool:
        """
        This assume you have already connected to the database.

        Args:
            sqldef (str): The SQL to create the table

        Returns:
            (bool): Whether it workesd or nhot
            """
        db = self.connectDB("postgres")
        sql = f"DROP DATABASE IF EXISTS users;"
        result = self.curs.execute(sql)
        # log.debug(f"RESULT: {result}")

        sql = f"CREATE DATABASE users WITH TEMPLATE = template0 ENCODING = 'UTF8' LOCALE_PROVIDER = libc LOCALE = 'en_US.UTF-8';"
        result = self.curs.execute(sql)
        # log.debug(f"RESULT: {result}")

        db = self.connectDB("users")
        sql = f"CREATE EXTENSION IF NOT EXISTS postgis"
        result = self.curs.execute(sql)
        # log.debug(f"RESULT: {result}")

        sql = f"DROP TYPE usertype CASCADE;"
        # result = self.curs.execute(sql)
        # log.debug(f"RESULT: {result}")

        # This defines the table schema
        if os.path.exists(f"{rootdir}/backend/{sqldef}"):
            with open(f"{rootdir}/backend/{sqldef}", "r") as file:
                sql = file.read()
                result = self.curs.execute(sql)
                # log.debug(f"RESULT: {result}")
                return True
        else:
            return False

    def create_boundary_database (self,
                                sqldef: str = "boundaries.sql",
                                ):
        """
        This assume you have already connected to the database.

        Args:
            sqldef (str): The SQL to create the table

        Returns:
            (bool): Whether it workesd or nhot
            """
        db = self.connectDB("postgres")
        sql = f"DROP DATABASE IF EXISTS users;"
        result = self.curs.execute(sql)
        # log.debug(f"RESULT: {result}")

        sql = f"CREATE DATABASE boundaries WITH TEMPLATE = template0 ENCODING = 'UTF8' LOCALE_PROVIDER = libc LOCALE = 'en_US.UTF-8';"
        result = self.curs.execute(sql)
        # log.debug(f"RESULT: {result}")

        db = self.connectDB("boundaries")
        sql = f"CREATE EXTENSION IF NOT EXISTS postgis"
        result = self.curs.execute(sql)
        # log.debug(f"RESULT: {result}")

        sql = f"DROP TYPE btype CASCADE;"
        # result = self.curs.execute(sql)
        # log.debug(f"RESULT: {result}")

        # This defines the table schema
        if os.path.exists(f"{rootdir}/backend/{sqldef}"):
            with open(f"{rootdir}/backend/{sqldef}", "r") as file:
                sql = file.read()
                result = self.curs.execute(sql)
                # log.debug(f"RESULT: {result}")
                return True
        else:
            return False

    def list_regions (self):
        regions = list()
        for region in self.geofabrik.regions:
            [[k, v]] = region.items()
            if k != 'rootdir':
                regions.append(k)

        return regions

    def list_sub_regions (self,
                          sub: str = None,
                            ) -> list:
        """
        List the sub regions for a region.

        Args:
            sub (str): The sub region name.

        Returns::
            (list): The list of regions
        """
        regions = list()
        for region in self.geofabrik.regions:
            [[k, v]] = region.items()
            if k == sub:
                return v

        return list()
   
    def download_OSM(self,
                    region: str = None,
                    subregion: str = None,    
                    dest: str = "/tmp/"
                    ) -> bool:
        """
        Download a file from GeoFabrik.

        Args:
            region (str): The major region, ie... 'North America'
            subregion (str): The sub region, ie... 'Colorado'
            dest (str): The output file name for the download.
        Returns:
            (bool): Whether the file downloaded sucessfully.
        """
        sub = str()
        for entry in self.geofabrik.regions[len(self.geofabrik.regions) - 1]['rootdir']:
            [[k, v]] = entry.items()
            if k == region:
                sub = v
                break

        region = region.lower().replace(' ', '-')
        subregion = subregion.lower().replace(' ', '-')
        dest += f"{subregion}.osm.pbf"
        uri = f"http://download.geofabrik.de/{region}/{sub}/{subregion}/{subregion}-latest.osm.pbf"
        return download_file(uri, dest)

    def import_OSM(self):
        """
        """
        importer = MapImporter()

    def import_boundary (self):
        """
        """
        pass


def main():
    """
    This program handles database admiistrative tasks.
    """
    parser = argparse.ArgumentParser(description="Administer Egress Databases")
    parser.add_argument("-v", "--verbose", nargs="?", const="0", help="verbose output")
    parser.add_argument("-u", "--uri", help="Database URI")
    parser.add_argument("-r", "--region", default="North America",
                            help="Region to download")
    parser.add_argument("-s", "--state", default="Colorado",
                            help="State to download")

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

    admin = EgressAdmin(args.uri)
    users = EgressUsers()
    # regions = egress.list_regions()
    # log.debug(f"REGIONS: {regions}")
    # regions = egress.list_sub_regions(args.region)
    # result = egress.download_OSM(args.region, args.state)
    # log.debug(f"DOWNLOAD: {result}")
    admin.create_user_database()
    admin.create_boundary_database()
    # egress.create_boundary_table()
    # log.debug(f"REGIONS: {regions}")
    # egress.import_OSM()
    # egress.import_boundary()
    
if __name__ == "__main__":
    """This is just a hook so this file can be run standalone during development."""
    main()
