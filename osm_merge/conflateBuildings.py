#!/usr/bin/python3

# Copyright (c) 2021, 2022, 2023, 2024, 2025, 2026 OpenStreetMap US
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

import argparse
import logging
import sys
from sys import argv

import geojson
from codetiming import Timer
from cpuinfo import get_cpu_info
from geojson import Feature, FeatureCollection, Polygon, MultiPolygon
from osm_merge.dbextract import DBExtract
# from osm_merge.geosupport import GeoSupport
# from geosupport import GeoSupport
# from osm_rawdata.postgres import uriParser
from shapely import wkb, wkt
from shapely.geometry import Polygon, shape, Point
import geopandas as gpd
from progress.spinner import PixelSpinner
import math
from osm_merge.yamlfile import YamlFile
from pathlib import Path

import osm_merge as om
rootdir = om.__path__[0]

# Instantiate logger
log = logging.getLogger(__name__)

# The number of threads is based on the CPU cores
info = get_cpu_info()
cores = info["count"]


class ConflateBuildings(DBExtract):
    def __init__(self,
                uri: str = None,
                blduri: str = None,
                ):
        """
        This class conflates data that has been imported into a postgres
        database using the osm-rawdata schema.

        Args:
            uri (str): The DB URI for OSM data
            blduri (str): The DB URI for building footprints

        Returns:
            (ConflateBuildings): An instance of this object
        """
        self.boundary = None
        self.filter = list()
        if uri:
            super().__init__("conflate")
        # self.create_tables()
            self.aoi = None
        self.yaml = None
        tmp = self.load_config()
        config = tmp.getEntries()
        self.abbrevs = config["tags"]

    def load_config (self,
                yamlspec: str = "abbreviations.yaml",
                ) -> dict:
        """
        Import a GeoJson AOI file into a geometry.

        Args:
            yamlspec (str): The YAML file to import

        Returns:
            (dict): the tags
            """

        if yamlspec.find('/') == -1:
            return YamlFile(f"{rootdir}/{yamlspec}")
        else:
            return YamlFile(yamlspec)

    def load_aoi(self,
                filespec: str,
                ) -> MultiPolygon:
        """
        Import a GeoJson AOI file into a geometry.

        Args:
            filespec (str): The GeoJson file to import

        Returns:
            (MultiPolygon): The AOI geometry
        """
        file = open(filespec, "r")
        boundary = geojson.load(file)
        polys = list()
        for feature in boundary["features"]:
            polys.append(feature["geometry"])
        self.aoi = MultiPolygon(polys)

        return self.aoi

    def merge_address(self,
                      addresses: str,
                      footfile: str,
                      yaml: list,
                      ) -> FeatureCollection:
        """
        Conflate two geoJson files.

        Args:
            addressses (str): Colorado address data
            footfile (str): building footprints
            yaml (list) Conversion data for address parsing

        Returns:
            (list): the features
        """
        addrs = gpd.read_file(addresses)
        foot = gpd.read_file(footfile)

        spin = PixelSpinner('Processing...')

        tags = self.list_to_dict(yaml[0])
        convert = self.list_to_dict(yaml[1])
        addr_tag = convert["addr:fullname"]
        buildings = list()
        for feature in foot.iterfeatures():
            spin.next()
            if feature["geometry"] is None:
                continue
            node = shape(feature["geometry"])
            address = addrs.iloc[addrs.sindex.query(node, predicate="intersects")]
            if len(address["geometry"]) == 0:
                # log.debug(f"{feature} already in OSM")
                continue
            # log.debug(f"{address} not in OSM")
            row = address.values[0].view().tolist()
            address = dict(zip(tags["tags"], row))
            fullname = address[addr_tag]
            if type(fullname) == float:
                continue
            pos = fullname.find(' ')
            number = fullname[:pos]
            street = fullname[pos:].strip()
            pt = Point(address["Latitude"], address["Longitude"])
            bld = shape(feature["geometry"])
            props = {"addr:housenumber": number, "addr:street": self.expand_name(street), "building": "yes"}
            buildings.append(Feature(properties = props, geometry = shape(feature["geometry"])))

        return FeatureCollection(buildings)

    def conflate_files(self,
                       osmfile: str,
                       footfile: str,
                       outfile: str,
                    ):
        """
        Conflate two geoJson files.

        Args:
            osmfile (str): OSM building data extract
            footfile (str): Building footprints
            outfile (str): The output file name for new buildings
        """
        osm = gpd.read_file(osmfile)
        foot = gpd.read_file(footfile)
        foot['savedindex']= foot.index #Save the index values as a new column
        #Find the polygons that intersect. Keep savedindex as a series
        intersecting = osm.sjoin(foot, how='inner')['savedindex']
        #Filter away these, "savedindex is not in intersecting"
        foot = foot[~foot.savedindex.isin(intersecting)]
        # foot.to_file(r'new-buildings.geojson')
        foot.to_file(outfile, driver="GeoJSON")

        # intersecting = osm.sjoin_nearest(foot.to_crs(4236), how='inner')['savedindex']
        # #Filter away these, "savedindex is not in intersecting"
        # foot = foot[~foot.savedindex.isin(intersecting)]
        # foot.to_file(r'new2-buildings.geojson')

        # intersecting = osm.overlaps(foot)
        # #Filter away these, "savedindex is not in intersecting"
        # foot = foot[~foot.savedindex.isin(intersecting)]
        # foot.to_file(r'new3-buildings.geojson')

    def expand_name (self,
                    fullname : str,
                    ) -> str:
        """
        Expand all the abbreviations.
        """
        fixed = str()
        for word in fullname.split(' '):
            try:
                fixed += f" {self.abbrevs[word.capitalize()]} "
            except:
                fixed += f" {word.capitalize()} "

        return fixed.replace("  ", " ").strip()

    def list_to_dict (self,
                      data: dict,
                      ) -> dict:
        """
        Convert the list of dicts to one big dict, used for parsing YAML files.
        """
        new = dict()
        for tag, value in data.items():
            if type(value) == dict:
                breakpoint()
            if tag == "tags":
                new[tag] = value
            elif tag == "convert":
                for entry in value:
                    if type(entry) == dict:
                        [[k, v]] = entry.items()
                        new[k] = v

        return new

def main():
    """This main function lets this class be run standalone by a bash script"""
    parser = argparse.ArgumentParser(
        prog="conflateDB",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="This program conflates external data with existing features from OSM.",
        epilog="""
This program conflates external data with existing features from OSM, and is focused on
buildings and addresses. It is a two step process. First the external building
footprints have to conflated with OpenStreetMap to find only new buildings. Then that
file is conflated with address data to produce the final result.

./conflateBuildings.py  -v -o osm-XCounty.geojson  -f footprints.geojson

./conflateBuildings.py  -v -a addrs-XCounty.geojson  -f new-buildings.geojson
""",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="verbose output")
    parser.add_argument("-f", "--footprints", help="Building footpints data Source")
    parser.add_argument("-o", "--osmdata",  help="OpenStreetMap data Source")
    parser.add_argument("-a", "--addresses",  help="Address data Source")
    parser.add_argument("-y", "--yaml", default="master.yaml", help="YAML config file for address datasets")
    parser.add_argument("-b", "--boundary", help="Boundary polygon to limit the data size")
    # parser.add_argument("-g", "--geo", help="import GeoJson into database for conflation")
    parser.add_argument("-u", "--outfile", help="Post conflation output file")

    # Need at least one operation
    if len(argv) == 1:
        parser.print_help()
        quit()

    args = parser.parse_args()

    # if verbose, dump to the terminal.
    if args.verbose:
        log.setLevel(logging.DEBUG)
        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(logging.DEBUG)
        formatter = logging.Formatter("%(threadName)10s - %(name)s - %(levelname)s - %(message)s")
        ch.setFormatter(formatter)
        log.addHandler(ch)

    # SELECT * fROM ways_poly WHERE tags->>'capture_dates_range' IS NOT NULL;

    # if args.osmdata[:3] == "PG:":
    #     pass

    cdb = ConflateBuildings()
    if args.yaml:
        config = cdb.load_config (args.yaml)
        # print(config.yaml)

    if args.boundary:
        aoiwkt = cdb.load_aoi(args.boundary)

    if args.addresses:
        if args.outfile:
            outfile = args.outfile
        else:
            outfile = f"merged-buildings{args.addresses.replace("addrs-", "")}"
        fc = cdb.merge_address(args.addresses, args.footprints, config.yaml)
        file = open(outfile, "w")
        geojson.dump(fc, file, indent=4)
        log.info(f"Wrote {outfile} ...")

    if args.osmdata:
        if args.outfile:
            outfile = args.outfile
        else:
            outfile = f"new-buildings{args.osmdata.replace("osm-", "")}"
        cdb.conflate_files(args.osmdata, args.footprints, outfile)
        log.info(f"Wrote {outfile} ...")

if __name__ == "__main__":
    """This is just a hook so this file can be run standlone during development."""
    main()
