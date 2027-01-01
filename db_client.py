import os
import re
import sqlite3


DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "kerala_transit.db"
)
_WRITE_STATEMENTS = {"INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "ALTER", "DROP"}
_SQL_COMMENT_PATTERN = re.compile(r"(?:\s|--[^\n]*\n|/\*.*?\*/)*([A-Za-z]+)", re.DOTALL)


def _statement_keyword(sql):
    match = _SQL_COMMENT_PATTERN.match(sql)
    return match.group(1).upper() if match else ""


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
        keyword = _statement_keyword(sql)
        if keyword == "BEGIN":
            self.connection._begin()
            self._set_empty_result()
            return self
        if keyword in {"COMMIT", "END"}:
            self.connection.commit()
            self._set_empty_result()
            return self
        if keyword == "ROLLBACK":
            self.connection.rollback()
            self._set_empty_result()
            return self
        if self.connection.in_transaction and keyword not in _WRITE_STATEMENTS:
            if self.connection._pending:
                raise sqlite3.OperationalError(
                    "Cannot read while Turso transaction writes are buffered"
                )
        if self.connection.in_transaction and keyword in _WRITE_STATEMENTS:
            self.connection._pending.append(
                ([(sql, parameters)], self, False)
            )
            self._set_empty_result()
            return self

        result = self.connection._client.execute(sql, parameters)
        self._set_result(result)
        return self

    def executemany(self, sql, parameter_sets):
        self._ensure_open()
        statements = [(sql, parameters) for parameters in parameter_sets]
        if not statements:
            self._set_empty_result()
            return self

        if self.connection.in_transaction:
            self.connection._pending.append((statements, self, True))
            self._set_empty_result()
            return self

        results = self.connection._client.batch(statements)
        self._set_batch_results(results)
        return self

    def executescript(self, sql_script):
        self._ensure_open()
        statement = ""
        statements = []
        for character in sql_script:
            statement += character
            if character == ";" and sqlite3.complete_statement(statement):
                if statement.strip():
                    statements.append((statement, ()))
                statement = ""
        if statement.strip():
            statements.append((statement, ()))
        if not statements:
            self._set_empty_result()
            return self

        if self.connection.in_transaction:
            self.connection._pending.append((statements, self, True))
            self._set_empty_result()
            return self

        self._set_batch_results(self.connection._client.batch(statements))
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

    def _set_batch_results(self, results):
        if not results:
            self._set_empty_result()
            return
        self._set_result(results[-1])
        self.rowcount = sum(result.rows_affected for result in results)
        if results[-1].last_insert_rowid is not None:
            self.lastrowid = results[-1].last_insert_rowid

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
        self._in_transaction = False
        self._pending = []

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
        if self._pending:
            results = self._client.batch(
                [
                    statement
                    for statements, _, _ in self._pending
                    for statement in statements
                ]
            )
            result_index = 0
            for statements, cursor, aggregate in self._pending:
                group_results = results[
                    result_index : result_index + len(statements)
                ]
                result_index += len(statements)
                if aggregate:
                    cursor._set_batch_results(group_results)
                else:
                    cursor._set_result(group_results[-1])
        self._pending.clear()
        self._in_transaction = False

    def rollback(self):
        self._ensure_open()
        self._pending.clear()
        self._in_transaction = False

    def close(self):
        if not self._closed:
            self._client.close()
            self._closed = True

    def _ensure_open(self):
        if self._closed:
            raise sqlite3.ProgrammingError("Cannot operate on a closed database")

    @property
    def in_transaction(self):
        return self._in_transaction

    def _begin(self):
        self._ensure_open()
        if self._in_transaction:
            raise sqlite3.OperationalError("A transaction is already active")
        self._pending.clear()
        self._in_transaction = True


def get_connection(db_path: str = DEFAULT_DB_PATH):
    database_url = os.environ.get("TURSO_DATABASE_URL")
    auth_token = os.environ.get("TURSO_AUTH_TOKEN")
    if bool(database_url) != bool(auth_token):
        raise RuntimeError(
            "Partial Turso configuration: both TURSO_DATABASE_URL and "
            "TURSO_AUTH_TOKEN must be set"
        )
    if database_url and auth_token:
        if database_url.startswith("libsql://"):
            database_url = "https://" + database_url[len("libsql://") :]
        return _TursoConnection(database_url, auth_token)

    connection = sqlite3.connect(db_path)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection
