#!/usr/bin/python3

# Copyright (c) 2026 OpenStreetMap US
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

from typing import Annotated
from fastapi import FastAPI, UploadFile, File, Form, APIRouter, Query
from shapely.geometry import Polygon, MultiPolygon
from starlette.responses import FileResponse
from osm_merge.utilities.egress import RouteAddrs
from typing import Annotated
from shapely.geometry import LineString, shape, Polygon, Point, MultiLineString, MultiPolygon
import geojson
import shapely
from shapely import wkt
from shapely.ops import unary_union
import logging
import gpxpy.gpx
from lxml import etree
from pydantic import BaseModel
from osm_merge.backend.egress_models import DBsIn, Response, AddrOut
from fastapi_pagination import Page, add_pagination, paginate
from osm_merge.backend.users import EgressUsers


class Item(BaseModel):
    name: str = "foo"
    description: str | None = None

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG, format="%(asctime)s - %(levelname)s - %(message)s")

app = FastAPI(
    title="Egress Planning",
    version="0.1",
    )
add_pagination(app)

# outer = APIRouter(
#     prefix="/helper",
#     tags=["helper"],
#     responses={404: {"description": "Not found"}},
# )

class Egress(RouteAddrs):
    def __init__(self):
        """
        """
        self.aoi = None
        self.major = None
        self.gpx = None
        self.highways = list()
        self.addresses = list()
        self.user_profile = None
        super().__init__()
        # highways = RouteAddrs(osmuri, routedb)
        # addresses = RouteAddrs(osmuri, routedb)
        # highways.create_temp_table(aoi, "highway", "ways_line", "highway_temp")
        # addresses.create_temp_table(aoi, "addresses", "nodes", "address_temp")
        # self.calculate_aoi()

    def calculate_aoi(self) -> MultiPolygon:
        """
        """
        polys = list()
        major = self._get_highways()
        for name, values in major.items():
            polys.append(values["buffer"])
            self.get_vertics(name)
            self.aoi = unary_union(polys)
        return self.aoi

    def get_all_addresses(self) -> list:
        """
        Get all of the addresses for display purposes.
        """
        self.create_address_view("/tmp/Gilpin.geojson")
        addrs = list()
        sql = f"SELECT tags->>'addr:housenumber', tags->>'addr:street', ST_AsText(geom) AS geom FROM address_view;"
        result = self.execute_query(sql, "address_view")
        if len(result) > 0:
            for entry in result:
                number = entry[0]
                street = entry[1]
                geom = entry[2]
                addrs.append({"number": number, "street": street, "geom": geom})

    def make_db_views(self,
                     filespec: str,
                        ):
        """
        """
        self.create_highway_view(filespec)
        self.create_address_view(filespec)

    def _get_highways (self):
        """
        """
        # self.major = self.find_major_highways()
        return self.major

    def create_profile (self) -> bool:
        pass

    def get_profile (self,
                     account: str,
                     ) -> dict:
        pass

    def process_routes (self,
                        routes: list,
                        start: Point,
                        targets: list,
                        ) -> str:
        """
        """
        tracks = list()
        gpx = gpxpy.gpx.GPX()
        gpx.nsmap = {'gpxx': 'http://www.garmin.com/xmlschemas/GpxExtensions/v3'}
        gpx.creator = "egress 0.1"
        
        for route in routes:
            gpx_track = gpxpy.gpx.GPXTrack()
            # gpx_track.name = f"{addr["number"]} {addr["street"]} Track #{routes.index(route)}"
            gpx.tracks.append(gpx_track)
            cnt = len(route) - 1
            # print(f"ROUTE: {route[0]["node"]}, {route[0]["edge"]} : {route[cnt]["node"]}, {route[cnt]["edge"]}")
            part, done = self.make_track(route, targets)
            gpx_track.segments.append(part)
            # Make the first point in the track be the address node so it's clear
            # which house uses which route.
            gpx.tracks[0].segments[0].points.insert(0, gpxpy.gpx.GPXTrackPoint(start.y, start.x))
            #  outfile = f"{addr["number"]}_{addr["street"].replace(" ", "_")}.gpx"
            dist = etree.Element("{gpxx}length", nsmap=gpx.nsmap)
            dist.text = f"Length {gpx_track.length_2d():.3f} meters or {(gpx_track.length_2d() / 0.3048):.3f} feet"
            gpx_track.extensions.append(dist)
        self.gpx = gpx
        return gpx.to_xml()

#
# These are the public APIs
#
egress = Egress() # base class for FasAPI
# base class for users database, which needs to already exist. It can be created
# using admin.py.
users = EgressUsers("users")

@app.get("/", description="Load the two databases")
# FIXME: the default database names are only for debugging!
async def get_default (osmdb: Annotated[str, Query()] = "colorado",
                       routedb: Annotated[str, Query()] = "gilpin_routing",
                       file: UploadFile = File(...)):
    if osmdb is None and routedb is None:
        return "need to supply database names!"

    egress.highways = RouteAddrs(osmdb, routedb)
    egress.addresses = RouteAddrs(osmdb, routedb)

    breakpoint()
    egress.create_temp_table(aoi, "highway", "ways_line", "highway_temp")
    egress.create_temp_table(aoi, "addresses", "nodes", "address_temp")

    return f"uri: {osmdb}, routedb: {routedb}"

@app.post("/login", description="Login to the system. FIXME: for now this is a hack")
async def user_login (login: Annotated[str, Query()] = "test", password: Annotated[str, Query()] = "poor"):
    egress.user_profile = users.get_user_profile(login=login)
    egress.user_profile["online"] = True
    users.set_online(egress.user_profile["id"], egress.user_profile["login"], True)

    if not egress.user_profile["type"] == 'ADMIN':
        return {"fullname": egress.user_profile["fullname"], "email": egress.user_profile["email"]}
    else:
        return egress.user_profile

@app.post("/logout", description="Logout of the system. FIXME: for now this is a hack")
async def user_logout ():
    breakpoint()
    if egress.user_profile:
        users.set_online(userid=egress.user_profile["id"], login=egress.user_profile["login"], status=False)
    # users.set_online(egress.user_profile["id"], egress.user_profile["login"], False)
    login = egress.user_profile["login"]
    egress.user_profile = None

    return {"msg": f"Goodbye {login}"}

@app.post("/create_profile", description="Create a user profile.")
async def create_profile(login,
                        fullname: str | None = None,
                        password: str | None = None,
                        housenumber: str | None = None,
                        street: str | None = None,
                        email: str | None = None,
                        phone: str | None = None,
                             ):
    profile = {
        "fullname": fullname,
        "login": login,
        "password": password,
        "housenumber": housenumber,
        "street": street,
        "email": email,
        "phone": phone,
        }

    result = users.create_user_profile (profile)
    if result:   
        return profile
    else:
        return {"msg": f"User login {login} already exists!"}

@app.post("/update_profile", description="Update a user profile. Only a Admin can access all of the data")
async def update_profile (login,
                        fullname: str | None = None,
                        password: str | None = None,
                        housenumber: str | None = None,
                        street: str | None = None,
                        email: str | None = None,
                        phone: str | None = None,
                             ):
    profile = {
        "fullname": fullname,
        "login": login,
        "password": password,
        "housenumber": housenumber,
        "street": street,
        "email": email,
        "phone": phone,
        }

    # FIXME: This is a hack for now till there is support for user types
    admin = False
    if not admin:
        return {"msg": f"You don't have admin priviledges!"}

    result = users.update_user_profile (profile)
    if result:
        return profile
    else:
        return {"msg": f"User login {login} already exists!"}

@app.post("/get_profile", description="Get a user profile. Only a Admin can access all of the data")
async def get_user_data (id, login: Annotated[str, Query()] = "test"):
    profile = users.get_user_profile(id, login)
    # FIXME: This is a hack for now till there is support for user types
    admin = False
    if not admin:
        return {"fullname": profile["fullname"], "email": profile["email"]}
    else:
        return profile

# @app.post("/aoi", description="Upload an AOI to reduce the data size")
# async def apply_aoi(file: UploadFile = File(...)):
#     # egress.create_highway_view(file.filename)
#     # egress.create_address_view(file.filename)
#     table = f"{file.filename.replace(".geojson", "")}_highways"
#     data = await file.read()
#     aoi = geojson.loads(data)
#     egress.populate_highway_temp(aoi, table)

#     return {
#         "filename": file.filename,
#         "content_type": file.content_type,
#     }

# FIXME: Drop the default values after debugging!
@app.get("/address", description="Generate routes using a street address")
async def get_route_for_address (number: Annotated[str, Query()] = "1305",
                                 street: Annotated[str, Query()] = "Upper Moon Gulch Road"):
    addr = egress.get_geom(number, street)
    node = shapely.wkt.loads(addr["geom"])[0]
    log.debug(f"Address {number} {street} is {node}")
    return get_route_for_coordinates (node.x, node.y)

# FIXME: Drop the default values after debugging!
@app.get("/coordinates", description="Generate routes using GPS coordinates.")
async def get_route_for_coordinates (lat: float = -105.51833,
                                     lon: float = 39.91271) -> dict:
    """
    Args:
        lat (float): the latitude
        lon (float): the longitude
    """
    breakpoint()
    node = Point(lat, lon)
    if node is None:
        log.warning(f"No suitable highways were found near {node}")
        return {"ERROR": "No suitable highways were found near {node}"}

    nearest = egress.find_nearest_vertex(node)
    if len(nearest) == 0:
        log.warning(f"No suitable nodes were found near {node}")
        return {"error": f"No suitable nodes were found near {node}"}
    else:
        log.debug(f"Found nearest vertex {nearest} to {node}")
    pt = shape(nearest["geom"])
    targets = egress.get_targets(pt, egress.aoi)

    if len(targets) == 0:
        log.warning(f"No targets found for {pt}")
        return {"ERROR": f"No targets found for {pt}"}
    else:
        log.debug(f"Found targets {targets}")
        routes = egress.make_route(nearest["id"], targets)
        if len(routes) == 0:
            log.warning(f"No routes were found!")
            return {"ERROR": "No routes were found!"}
        else:
            log.debug(f"There are {len(routes)} routes in the result.")
            gpx = egress.process_routes(routes, node, targets)

    return {"nearest": nearest, "targets": targets, "gpx": gpx}

@app.get("/download", description="Download the GPX file of the egress routes")
async def download_gpx (outfile: str) -> bool:
    with open(outfile, "w") as gpxfile:
        if egress.gpx is None:
            log.error(f"No GPX data!")
            return False
        else:
            gpxfile.write(egress.gpx.to_xml())
            log.debug(f"Wrote {outfile}")
    # return f"apply_aoi({file.filename})"
    return True

@app.get("/get_addresses", description="Get a list of all addresses or a single street")
# async def get_addresses (street:str, Page[AddrOut]:
async def get_addresses (street:str = None) ->bool:
    if street:
        addrs = egress.get_addrs(street)
    else:
        addrs = egress.get_all_addresses()
    log.debug(f"FIXME: {len(addrs)}")
    # return paginate(users)
    return True
