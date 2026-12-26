import logging
from dataclasses import dataclass

import pandas as pd
import psycopg2.extras

logger = logging.getLogger("pipeline.load")


@dataclass(frozen = True)
class UpsertResult:
    inserted: int
    updated: int
    unchanged: int


def build_upsert_query(table_name, columns, conflict_columns, keep_existing_columns=()):
    """Build an INSERT ... ON CONFLICT DO UPDATE statement.
    
    - Existing rows are only rewritten if a value actually changed.
    - Columns in keep_existing_columns keep their stored value when the  incoming value is NULL (e.g. a moving average with too little history).
    - Table and column names come from code, never from user input.
    """
    unknown = set(conflict_columns) - set(columns)
    if unknown:
        raise ValueError(f"Conflict columns not in data: {sorted(unknown)}")

    unknown_keep = set(keep_existing_columns) - set(columns)
    if unknown_keep:
        raise ValueError(f"keep_existing_columns not in data: {sorted(unknown_keep)}")

    update_columns = [c for c in columns if c not in conflict_columns]
    insert_part = f"INSERT INTO {table_name} AS t ({', '.join(columns)}) VALUES %s"
    conflict_part = f"ON CONFLICT ({', '.join(conflict_columns)})"
    if not update_columns:
        return f"{insert_part} {conflict_part} DO NOTHING"

    new_value = {
        c: f"COALESCE(EXCLUDED.{c}, t.{c})" if c in keep_existing_columns else f"EXCLUDED.{c}"
        for c in update_columns
    }
    set_clause = ", ".join(f"{c} = {new_value[c]}" for c in update_columns)
    old_row = ", ".join(f"t.{c}" for c in update_columns)
    new_row = ", ".join(new_value[c] for c in update_columns)
    return (
        f"{insert_part} {conflict_part} DO UPDATE SET {set_clause} "
        f"WHERE ({old_row}) IS DISTINCT FROM ({new_row}) "
        f"RETURNING (t.xmax = 0)"
    )


def upsert_dataframe(cursor, df, table_name, conflict_columns, keep_existing_columns=()):
    if df is None or df.empty:
        raise ValueError(f"No data to load for {table_name}")
    
    duplicated = df.duplicated(subset=conflict_columns, keep=False)
    if duplicated.any():
        raise ValueError(
            f"{int(duplicated.sum())} duplicate rows for {conflict_columns} "
            f"in the data for {table_name}"
        )

    columns = list(df.columns)
    has_updates = any(c not in conflict_columns for c in columns)
    query = build_upsert_query(table_name, columns, conflict_columns, keep_existing_columns)
    data = [tuple(None if pd.isna(v) else v for v in row) for row in df.to_numpy()]

    if has_updates:
         rows = psycopg2.extras.execute_values(cursor, query, data, page_size=1000, fetch=True)
         inserted = sum(1 for (was_inserted,) in rows if was_inserted)
         updated = len(rows) - inserted
         return UpsertResult(inserted, updated, unchanged=len(df) - len(rows))

    psycopg2.extras.execute_values(cursor, query, data, page_size=1000, fetch=False)
    inserted = max(cursor.rowcount, 0)
    return UpsertResult(inserted, updated=0, unchanged=len(df) - inserted)