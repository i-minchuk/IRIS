"""Идемпотентные помощники для Alembic-миграций (guarded-операции).

Миграция d1f2a3b4c5d6_sync_schema_with_models приводит схему к актуальным
моделям, поэтому более поздние миграции на чистой БД видят уже существующие
таблицы/колонки/индексы. Обёртки ниже делают их безопасными и на чистой БД,
и на БД, где объекты ещё не созданы.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy import inspect

from alembic import op


def _inspector():
    return inspect(op.get_bind())


def has_table(table_name: str) -> bool:
    return _inspector().has_table(table_name)


def has_column(table_name: str, column_name: str) -> bool:
    insp = _inspector()
    if not insp.has_table(table_name):
        return False
    return column_name in {c["name"] for c in insp.get_columns(table_name)}


def has_index(table_name: str, index_name: str) -> bool:
    insp = _inspector()
    if not insp.has_table(table_name):
        return False
    return index_name in {ix["name"] for ix in insp.get_indexes(table_name)}


def has_foreign_key(table_name: str, column_name: str, ref_table: str) -> bool:
    insp = _inspector()
    if not insp.has_table(table_name):
        return False
    for fk in insp.get_foreign_keys(table_name):
        if (
            fk.get("constrained_columns") == [column_name]
            and fk.get("referred_table") == ref_table
        ):
            return True
    return False


def add_column_if_missing(table_name: str, column: sa.Column) -> None:
    if has_column(table_name, column.name):
        return
    op.add_column(table_name, column)


def create_table_if_missing(table_name: str, *columns, **kwargs) -> None:
    if has_table(table_name):
        return
    op.create_table(table_name, *columns, **kwargs)


def create_index_if_missing(
    index_name: str, table_name: str, columns, unique: bool = False
) -> None:
    if has_index(table_name, index_name):
        return
    op.create_index(index_name, table_name, columns, unique=unique)


def create_foreign_key_if_missing(
    name, source_table, referent_table, local_cols, remote_cols, **kw
) -> None:
    if has_foreign_key(source_table, local_cols[0], referent_table):
        return
    op.create_foreign_key(
        name, source_table, referent_table, local_cols, remote_cols, **kw
    )
