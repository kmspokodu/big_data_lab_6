"""Redis data source protocol.

This module defines a shared protocol for model-source interaction using Redis.
The model reads source data from keys under `source:<name>` and writes results to
keys under `result:<name>`. The protocol uses:
    - `source:<name>:meta` for metadata and status.
    - `source:<name>:lines` for text lines.
    - `source:<name>:rows` for JSON rows of CSV features.
    - `result:<name>:hash` for hash-like model outputs.
    - `result:<name>:list` for JSON result lists.
"""

import csv
import json
import os
import random
from typing import Any, Dict, Iterable, List, Optional

import redis
import sys

import csv

csv.field_size_limit(sys.maxsize)


def get_redis_client(host: Optional[str] = None, port: Optional[int] = None, db: int = 0) -> redis.Redis:
    host = host or os.getenv("REDIS_HOST", "localhost")
    port = int(port or os.getenv("REDIS_PORT", 6379))
    return redis.Redis(host=host, port=port, db=db, decode_responses=True)


def _source_key(name: str, key_type: str) -> str:
    return f"source:{name}:{key_type}"


def _result_key(name: str, key_type: str) -> str:
    return f"result:{name}:{key_type}"


def clear_source_data(name: str) -> None:
    client = get_redis_client()
    client.delete(
        _source_key(name, "meta"),
        _source_key(name, "lines"),
        _source_key(name, "rows"),
        _result_key(name, "hash"),
        _result_key(name, "list"),
    )


def set_status(name: str, status: str) -> None:
    client = get_redis_client()
    client.hset(_source_key(name, "meta"), "status", status)


def get_status(name: str) -> str:
    client = get_redis_client()
    return client.hget(_source_key(name, "meta"), "status") or "unknown"


def export_text_source(name: str, path: str) -> int:
    client = get_redis_client()
    clear_source_data(name)

    lines: List[str] = []
    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            lines.append(line.rstrip("\n"))

    if lines:
        client.rpush(_source_key(name, "lines"), *lines)

    client.hset(
        _source_key(name, "meta"),
        mapping={
            "type": "text",
            "path": path,
            "status": "ready",
            "rows": str(len(lines)),
        },
    )
    return len(lines)


def load_text_source(name: str) -> List[str]:
    client = get_redis_client()
    return client.lrange(_source_key(name, "lines"), 0, -1)


def export_csv_source(
    name: str,
    path: str,
    separator: str = "\t",
    header: bool = True,
    selected_columns: Optional[List[str]] = None,
    sample_fraction: float = 1.0,
) -> int:
    client = get_redis_client()
    clear_source_data(name)

    row_count = 0
    with open(path, "r", encoding="utf-8") as file:
        if header:
            reader = csv.DictReader(file, delimiter=separator)
        else:
            reader = csv.reader(file, delimiter=separator)

        for raw_row in reader:
            if sample_fraction < 1.0 and random.random() > sample_fraction:
                row_count += 1
                continue

            if header:
                row = raw_row
            else:
                row = {str(idx): value for idx, value in enumerate(raw_row)}

            record: Dict[str, Any] = {}
            if selected_columns:
                for key in selected_columns:
                    raw_value = row.get(key, "")
                    try:
                        record[key] = float(raw_value) if raw_value != "" else None
                    except ValueError:
                        record[key] = None
            else:
                for key, raw_value in row.items():
                    try:
                        record[key] = float(raw_value) if raw_value != "" else raw_value
                    except ValueError:
                        record[key] = raw_value

            client.rpush(_source_key(name, "rows"), json.dumps(record, ensure_ascii=False))
            row_count += 1

    client.hset(
        _source_key(name, "meta"),
        mapping={
            "type": "csv",
            "path": path,
            "separator": separator,
            "header": str(header),
            "status": "ready",
            "rows": str(row_count),
            "selected_columns": json.dumps(selected_columns or []),
            "sample_fraction": str(sample_fraction),
        },
    )
    return row_count


def load_csv_source(name: str) -> List[Dict[str, Any]]:
    client = get_redis_client()
    raw_rows = client.lrange(_source_key(name, "rows"), 0, -1)
    return [json.loads(raw_row) for raw_row in raw_rows if raw_row]


def save_results_hash(name: str, result: Dict[str, Any]) -> None:
    client = get_redis_client()
    client.delete(_result_key(name, "hash"))
    cleaned = {str(k): str(v) for k, v in result.items()}
    if cleaned:
        client.hset(_result_key(name, "hash"), mapping=cleaned)
    client.hset(_source_key(name, "meta"), "status", "done")


def save_results_list(name: str, result: Iterable[Any]) -> None:
    client = get_redis_client()
    client.delete(_result_key(name, "list"))
    for item in result:
        client.rpush(_result_key(name, "list"), json.dumps(item, ensure_ascii=False))
    client.hset(_source_key(name, "meta"), "status", "done")


def load_results_hash(name: str) -> Dict[str, str]:
    client = get_redis_client()
    return client.hgetall(_result_key(name, "hash"))


def load_results_list(name: str) -> List[Any]:
    client = get_redis_client()
    raw_items = client.lrange(_result_key(name, "list"), 0, -1)
    return [json.loads(item) for item in raw_items if item]
