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

import logging
import os
import re
import sys
import argparse
from sys import argv
from pathlib import Path
import contextlib


class EgressUsers(object):
    def __init__(self,
                uri: str = None,
                ):
        if uri is not None:
            self.connectDB(uri)
        self.db = None
        self.cur= None    

    def connectDB (self,
                  uri: str = "users",
                  ):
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
                self.db.autocommit = True
                self.curs = self.db.cursor()
                log.info(f"Connected to database {db} on {host}")
            except Exception as e:
                log.error(f"Couldn't connect to database: {e}")

    def create_user_profile (self,
                            data: dict,
                            ) -> bool:
        pass

    def query_user_profile (self):
        pass

    def edit_user_profile (self):
        pass

# Instantiate logger
log = logging.getLogger(__name__)

import osm_merge as om
rootdir = om.__path__[0]

def main():
    """
    This base class handles the users database. it is not degined to be run standalone
    except for debugging.
    """
    parser = argparse.ArgumentParser(description="Administer Egress User Database")
    parser.add_argument("-v", "--verbose", nargs="?", const="0", help="verbose output")
    parser.add_argument("-u", "--uri", default="localhost/users", help="Database URI")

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

if __name__ == "__main__":
    """This is just a hook so this file can be run standalone during development."""
    main()
