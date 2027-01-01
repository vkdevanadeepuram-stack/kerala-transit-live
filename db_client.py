import os
import sqlite3


DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "kerala_transit.db"
)


class _TursoRow:
    def __init__(self, columns, values):
        self._columns = tuple(columns)
        self._values = tuple(values)
        self._column_indexes = {
            column: index for index, column in enumerate(self._columns)
        }

    def __getitem__(self, key):
        if isinstance(key, str):
            key = self._column_indexes[key]
        return self._values[key]

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)

    def keys(self):
        return self._columns


class _TursoCursor:
    def __init__(self, connection):
        self.connection = connection
        self.arraysize = 1
        self.description = None
        self.rowcount = -1
        self.lastrowid = None
        self._rows = []
        self._row_index = 0
        self._closed = False

    def execute(self, sql, parameters=()):
        self._ensure_open()
        result = self.connection._client.execute(sql, parameters)
        self._set_result(result)
        return self

    def executemany(self, sql, parameter_sets):
        self._ensure_open()
        statements = [(sql, parameters) for parameters in parameter_sets]
        if not statements:
            self._set_empty_result()
            return self

        results = self.connection._client.batch(statements)
        self._set_result(results[-1])
        self.rowcount = sum(result.rows_affected for result in results)
        if results[-1].last_insert_rowid is not None:
            self.lastrowid = results[-1].last_insert_rowid
        return self

    def executescript(self, sql_script):
        self._ensure_open()
        statement = ""
        for character in sql_script:
            statement += character
            if character == ";" and sqlite3.complete_statement(statement):
                if statement.strip():
                    self.execute(statement)
                statement = ""
        if statement.strip():
            self.execute(statement)
        return self

    def fetchone(self):
        self._ensure_open()
        if self._row_index >= len(self._rows):
            return None
        row = self._rows[self._row_index]
        self._row_index += 1
        return self._make_row(row)

    def fetchmany(self, size=None):
        self._ensure_open()
        if size is None:
            size = self.arraysize
        rows = self._rows[self._row_index : self._row_index + size]
        self._row_index += len(rows)
        return [self._make_row(row) for row in rows]

    def fetchall(self):
        self._ensure_open()
        rows = self._rows[self._row_index :]
        self._row_index = len(self._rows)
        return [self._make_row(row) for row in rows]

    def close(self):
        self._closed = True
        self._rows = []

    def __iter__(self):
        return self

    def __next__(self):
        row = self.fetchone()
        if row is None:
            raise StopIteration
        return row

    def _set_result(self, result):
        columns = tuple(result.columns)
        self.description = [
            (column, None, None, None, None, None, None) for column in columns
        ]
        self._rows = list(result.rows)
        self._row_index = 0
        self.rowcount = result.rows_affected
        self.lastrowid = result.last_insert_rowid

    def _set_empty_result(self):
        self.description = None
        self._rows = []
        self._row_index = 0
        self.rowcount = 0
        self.lastrowid = None

    def _make_row(self, row):
        row_factory = self.connection.row_factory
        if row_factory is sqlite3.Row:
            return _TursoRow(
                [description[0] for description in self.description or ()], row
            )
        if row_factory is not None:
            return row_factory(self, row)
        return row

    def _ensure_open(self):
        if self._closed:
            raise sqlite3.ProgrammingError("Cannot operate on a closed cursor")


class _TursoConnection:
    def __init__(self, url, auth_token):
        import libsql_client

        self._client = libsql_client.create_client_sync(
            url=url, auth_token=auth_token
        )
        self.row_factory = None
        self._closed = False

    def cursor(self):
        self._ensure_open()
        return _TursoCursor(self)

    def execute(self, sql, parameters=()):
        return self.cursor().execute(sql, parameters)

    def executemany(self, sql, parameter_sets):
        return self.cursor().executemany(sql, parameter_sets)

    def executescript(self, sql_script):
        return self.cursor().executescript(sql_script)

    def commit(self):
        self._ensure_open()
        # HTTPS execute requests commit individually; the client has no transaction API.

    def close(self):
        if not self._closed:
            self._client.close()
            self._closed = True

    def _ensure_open(self):
        if self._closed:
            raise sqlite3.ProgrammingError("Cannot operate on a closed database")


def get_connection(db_path: str = DEFAULT_DB_PATH):
    database_url = os.environ.get("TURSO_DATABASE_URL")
    auth_token = os.environ.get("TURSO_AUTH_TOKEN")
    if database_url and auth_token:
        if database_url.startswith("libsql://"):
            database_url = "https://" + database_url[len("libsql://") :]
        return _TursoConnection(database_url, auth_token)

    connection = sqlite3.connect(db_path)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection
