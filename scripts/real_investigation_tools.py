"""Restrict real inspection results to known synthetic-fixture metadata."""
import math

import inspect_workload


COLUMNS = {
    'qp_accounts': {'aid': 'integer', 'bid': 'integer', 'abalance': 'integer', 'filler': 'text'},
    'qp_history': {'hid': 'integer', 'aid': 'integer', 'delta': 'integer',
                   'mtime': 'timestamp without time zone', 'filler': 'text'},
}
INDEXES = {'qp_accounts_pkey': ('qp_accounts', 'aid'), 'qp_history_pkey': ('qp_history', 'hid')}
NODE_TYPES = {'Limit', 'Sort', 'Seq Scan', 'Index Scan', 'Index Only Scan', 'Bitmap Heap Scan',
              'Bitmap Index Scan', 'Aggregate', 'Gather', 'Gather Merge', 'Result'}


class FilterError(Exception):
    """Inspection cannot be safely reduced to the allowed fixture fields."""


def inspect_schema(*, timeout_seconds=30):
    data = inspect_workload.inspect_schema(timeout_seconds=timeout_seconds)
    if not isinstance(data, dict) or data.get('possibly_truncated') is not False:
        raise FilterError('Schema missing or possibly truncated')
    columns, indexes = data.get('columns'), data.get('indexes')
    if not isinstance(columns, list) or not isinstance(indexes, list) or len(columns) != 9 or len(indexes) > 2:
        raise FilterError('Unexpected fixture schema')
    selected_columns, selected_indexes, seen = [], [], set()
    for col in columns:
        if not isinstance(col, dict):
            raise FilterError('Unexpected fixture column')
        table, name, kind = col.get('table_name'), col.get('name'), col.get('data_type')
        if (not isinstance(table, str) or table not in COLUMNS or not isinstance(name, str)
                or name not in COLUMNS[table] or kind != COLUMNS[table][name]
                or col.get('not_null') is not True or (table, name) in seen):
            raise FilterError('Unexpected fixture column')
        seen.add((table, name))
        selected_columns.append({'table_name': table, 'name': name, 'data_type': kind, 'not_null': True})
    seen_indexes = set()
    for index in indexes:
        if not isinstance(index, dict):
            raise FilterError('Unexpected fixture index')
        name, table = index.get('name'), index.get('table_name')
        if not isinstance(name, str) or name not in INDEXES or name in seen_indexes:
            raise FilterError('Unexpected fixture index')
        expected_table, column = INDEXES[name]
        definition = f'CREATE UNIQUE INDEX {name} ON public.{expected_table} USING btree ({column})'
        if table != expected_table or index.get('definition') != definition:
            raise FilterError('Unexpected fixture index definition')
        seen_indexes.add(name)
        selected_indexes.append({'table_name': table, 'name': name, 'columns': [column], 'unique': True})
    return {'columns': selected_columns, 'indexes': selected_indexes, 'possibly_truncated': False}


def inspect_workload_stats(*, timeout_seconds=30):
    data = inspect_workload.inspect_workload_stats(timeout_seconds=timeout_seconds)
    rows = data.get('statements') if isinstance(data, dict) else None
    if not isinstance(rows, list) or len(rows) > 10:
        raise FilterError('Unexpected workload statistics')
    selected = []
    for row in rows:
        if not isinstance(row, dict) or type(row.get('calls')) is not int or row['calls'] <= 0:
            raise FilterError('Unexpected workload statistics')
        if type(row.get('text_truncated')) is not bool:
            raise FilterError('Unexpected workload statistics')
        for key in ('total_exec_ms', 'mean_exec_ms'):
            value = row.get(key)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise FilterError('Unexpected workload statistics')
        selected.append({key: row[key] for key in ('calls', 'total_exec_ms', 'mean_exec_ms', 'text_truncated')})
    # Ranks identify rows only within this response, not fixture query names.
    return {'statements': selected, 'query_identity': 'not_mapped', 'cumulative': True}


def inspect_plan(query_name, *, timeout_seconds=30):
    if not isinstance(query_name, str) or query_name not in ('Q1', 'Q2', 'Q3'):
        raise FilterError('Unknown fixture query')
    data = inspect_workload.inspect_plan(query_name, timeout_seconds=timeout_seconds)
    if not isinstance(data, dict) or data.get('query_name') != query_name or not isinstance(data.get('plan'), dict):
        raise FilterError('Unexpected plan')
    count = [0]

    def node(source, depth):
        count[0] += 1
        if depth > 12 or count[0] > 50 or not isinstance(source, dict):
            raise FilterError('Plan exceeds structural limits')
        kind = source.get('Node Type')
        if not isinstance(kind, str) or kind not in NODE_TYPES:
            raise FilterError('Unexpected plan node')
        result = {'node_type': kind}
        for field, output, allowed in (('Relation Name', 'relation', COLUMNS), ('Index Name', 'index', INDEXES)):
            if field in source:
                value = source[field]
                if not isinstance(value, str) or value not in allowed:
                    raise FilterError('Unexpected plan identifier')
                result[output] = value
        for field, output in (('Plan Rows', 'estimated_rows'), ('Total Cost', 'total_cost')):
            if field in source:
                value = source[field]
                if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                    raise FilterError('Unexpected plan estimate')
                result[output] = value
        children = source.get('Plans', [])
        if not isinstance(children, list):
            raise FilterError('Unexpected plan children')
        if children:
            result['children'] = [node(child, depth + 1) for child in children]
        return result

    return {'query_name': query_name, 'plan': node(data['plan'].get('Plan'), 0)}
