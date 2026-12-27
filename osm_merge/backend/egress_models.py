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
from shapely.geometry import LineString, shape, Polygon, Point, MultiLineString, MultiPolygon
import shapely
import logging
import gpxpy.gpx
from pydantic import BaseModel, Field

log = logging.getLogger(__name__)

#
# Input Models
#
class DBsIn(BaseModel):
    osmdb: str = Field(
        ...,
        title="barfoo",
        description="foobar",
        )
    pgrdb: str = Field(
        ...,
        title="furby",
        description="barby",
        )

class AddrIn(BaseModel):
    number: str
    street: str

class CoordsIn(BaseModel):
    lat: float
    lon: float

class GpxIn(BaseModel):
    gpx: str

#
# Output models
#
class Response(BaseModel):
    code: int
    data: str

class GpxOut(BaseModel):
    gpx: str

class AddrOut(BaseModel):
    number: str
    street: str
    geom: str

