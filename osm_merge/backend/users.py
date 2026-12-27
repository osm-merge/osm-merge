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
import psycopg2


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
        """
        """
        self.curs = None
        self.db = None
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


        usertype = "DEFAULT"
        columns = str()
        values = str()
        for key, value in data.items():
            if value is not None:
                columns += f'\"{key}\", '
                values += f'\"{value}\", '

        sql = f"INSERT INTO users ({columns[:-2]}) VALUES({values[:-2].replace('\"', "\'")})"
        # print(sql)
        try:
            result = self.curs.execute(sql)
            # print(result)
        except:
            log.error(f"User login {data["login"]} already exists!")
            return False

        return True

    def get_user_profile (self,
                            id: int = None,
                            login: str = None,
                            ) -> dict:
        """
        """
        if id is not None:
            sql = f"SELECT row_to_json(users) as row FROM users WHERE id=\'{id}\' LIMIT 1;"
        elif login is not None:
            sql = f"SELECT row_to_json(users) as row FROM users WHERE login=\'{login}\' LIMIT 1;"
        # print(sql)
        try:
            self.curs.execute(sql)
            result = self.curs.fetchone()
        except:
            log.error(f"User login {login} does not exist")
            return dict()

        # print(result)
        return result[0]

    def update_user_profile (self,
                            profile: dict,
                            ) -> bool:
        """
        You need to be an ADMIN to execute this function.
        """
        columns = "SET "
        for key, value in profile.items():
            if value is not None:
                columns += f"{key} = \'{value}\', "

        if "id" in profile and "login" in profile:
            sql = f"UPDATE users {columns[:-2]} WHERE id=\'{profile["id"]}\' AND login=\'{profile["login"]}\'"
        elif "id" in profile:
            sql = f"UPDATE users {columns[:-2]} WHERE id=\'{profile["id"]}\'"
        elif "login" in profile:
            sql = f"UPDATE users {columns[:-2]} WHERE login=\'{profile["login"]}\'"
        # print(sql)
        try:
            result = self.curs.execute(sql)
            # print(result)
        except:
            log.error(f"User login {profile["login"]} already exists!")
            return False

        return True

    def set_online (self,
                    userid: int = None,
                    login: str = None,
                    status: bool = True,
                    ) -> bool:
        """
        """
        #if not id and not login:
        #    return False
        if status:
            online = "true"
        else:
            online = "false"
        sql = f"UPDATE users SET online = \'{online}\' WHERE id=\'{userid}\';"
        # print(sql)
        try:
            result = self.curs.execute(sql)
            # print(result)
        except:
            log.error(f"User login {login} does not exist!")
            return False

        return True

    def remove_user_profile (self,
                            id: int = None,
                            login: str = None,
                            ) -> bool:
        """
        You need to be an ADMIN to execute this function.
        """
        if id is not None:
            sql = f"DELETE FROM users WHERE id=\'{id}\'"
        elif login is not None:
            sql = f"DELETE FROM users WHERE login=\'{login}\'"
        try:
            result = self.curs.execute(sql)
            # log.debug(f"RESULT: {result}")
        except:
            log.error(f"User with ID {id} or login with {login} does not exist")
            return False

        return True

    def reset_user_table (self):
        """
        You need to be an ADMIN to execute this function. This will delete
        all the data and reset the index for auto sequening!
        """
        sql = "DELETE FROM users;"
        result = self.curs.execute(sql)
        # log.debug(f"RESULT: {result}")
        sql = f"ALTER SEQUENCE users_id_seq RESTART WITH 1;"
        result = self.curs.execute(sql)
        # log.debug(f"RESULT: {result}")

#
# Instantiate logger
log = logging.getLogger(__name__)

import osm_merge as om
rootdir = om.__path__[0]

def main():
    """
    This base class handles the users database. it is not designed to be run standalone
    except for debugging.
    """
    parser = argparse.ArgumentParser(description="Administer Egress User Database")
    parser.add_argument("-v", "--verbose", nargs="?", const="0", help="verbose output")
    parser.add_argument("-u", "--uri", default="localhost/users", help="Database URI")
    parser.add_argument("-r", "--reset", default="localhost/users", help="Reset the user database")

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

    users = EgressUsers("users")

    result = users.remove_user_profile(login='jerry')
    if result:
        log.info(f"Removed fake user profile")

    profile = {'fullname': 'Jerry Garcia', 'login': 'jerry', 'password': None, 'housenumber': None, 'street': None, 'email': 'jerry@garcia.com', 'phone': '1234567890'}
    result = users.create_user_profile(profile)
    if result:
        log.info(f"Created fake user profile")

    profile = users.get_user_profile (login='jerry')
    if profile is not None:
        log.info(f"Retrieved fake user profile")
    # print(profile)

    profile["type"] = "FIRE"
    result = users.update_user_profile(profile)

    #if args.reset:
    #    result = users.reset_user_table()

if __name__ == "__main__":
    """This is just a hook so this file can be run standalone during development."""
    main()
