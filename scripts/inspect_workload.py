"""Read bounded schema metadata from the local synthetic target."""

import json
import math
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
SQL = """
BEGIN READ ONLY;
SET LOCAL statement_timeout = '10s';
SET LOCAL lock_timeout = '3s';
SELECT json_build_object(
  'database', current_database(), 'user', current_user,
  'columns', (SELECT coalesce(json_agg(row_to_json(c)), '[]'::json) FROM (
    SELECT left(t.relname, 63) AS table_name, left(a.attname, 63) AS name,
           left(format_type(a.atttypid, a.atttypmod), 256) AS data_type,
           a.attnotnull AS not_null
    FROM pg_class t JOIN pg_namespace n ON n.oid = t.relnamespace
    JOIN pg_attribute a ON a.attrelid = t.oid
    WHERE n.nspname = 'public' AND t.relname IN ('qp_accounts', 'qp_history')
      AND t.relkind IN ('r', 'p') AND a.attnum > 0 AND NOT a.attisdropped
    ORDER BY t.relname, a.attnum LIMIT 100
  ) c),
  'indexes', (SELECT coalesce(json_agg(row_to_json(i)), '[]'::json) FROM (
    SELECT left(tablename, 63) AS table_name, left(indexname, 63) AS name,
           left(indexdef, 2048) AS definition
    FROM pg_indexes WHERE schemaname = 'public'
      AND tablename IN ('qp_accounts', 'qp_history')
    ORDER BY tablename, indexname LIMIT 50
  ) i)
);
COMMIT;
"""

STATS_SQL = """
BEGIN READ ONLY;
SET LOCAL statement_timeout = '10s';
SET LOCAL lock_timeout = '3s';
SELECT json_build_object(
  'database', current_database(), 'user', current_user,
  'statements', (SELECT coalesce(json_agg(row_to_json(s) ORDER BY s.total_exec_ms DESC, s.query_id), '[]'::json)
    FROM (SELECT queryid::text AS query_id, left(query, 512) AS query_text,
                 length(query) > 512 AS text_truncated, calls,
                 total_exec_time AS total_exec_ms, mean_exec_time AS mean_exec_ms
          FROM public.pg_stat_statements
          WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database())
            AND queryid IS NOT NULL AND calls > 0
          ORDER BY total_exec_time DESC, queryid::text LIMIT 10) s)
);
COMMIT;
"""

# Read the password from stdin, not an argument or environment visible to Docker.
CONNECTION = ('IFS= read -r PGPASSWORD; export PGPASSWORD; '
              'exec psql -X -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 '
              '-U querypilot_investigator_login -d querypilot_workload')


class InspectionError(Exception):
    """An inspection failed without exposing native command output."""


def _read_target(sql):
    """Run a caller-owned fixed query using the restricted local login."""
    password = os.environ.get('QUERYPILOT_INVESTIGATOR_PASSWORD', '')
    if not password or '\n' in password or '\r' in password:
        raise InspectionError('Investigator password missing or invalid')
    command = ['docker', 'compose', '-f', str(ROOT / 'compose.yaml'),
               '--env-file', str(ROOT / '.env'), 'exec', '-T', 'target',
               'sh', '-c', CONNECTION]
    try:
        result = subprocess.run(command, input=(password + '\n' + sql).encode('utf-8'),
                                capture_output=True, cwd=ROOT, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InspectionError('Target inspection unavailable or timed out') from exc
    if result.returncode:
        raise InspectionError('Target inspection failed; native output suppressed')
    try:
        data = json.loads(result.stdout)
        if (not isinstance(data, dict) or data.get('database') != 'querypilot_workload'
                or data.get('user') != 'querypilot_investigator_login'):
            raise ValueError('Unexpected identity')
    except (ValueError, UnicodeDecodeError) as exc:
        raise InspectionError('Invalid inspection output') from exc
    return data


def inspect_schema():
    """Return metadata for the two fixed fixture tables; accept no SQL input."""
    data = _read_target(SQL)
    if (not isinstance(data.get('columns'), list)
                or not isinstance(data.get('indexes'), list)
                or not data['columns'] or len(data['columns']) > 100
                or len(data['indexes']) > 50):
        raise InspectionError('Invalid inspection output')
    # Equal-to-limit results may have been clipped; do not imply completeness.
    data['possibly_truncated'] = (len(data['columns']) == 100 or len(data['indexes']) == 50
                                  or any(len(index.get('definition', '')) == 2048
                                         for index in data['indexes'] if isinstance(index, dict)))
    return data


def inspect_workload_stats():
    """Return up to ten untrusted recorded statements for the current database."""
    data = _read_target(STATS_SQL)
    statements = data.get('statements')
    if not isinstance(statements, list) or len(statements) > 10:
        raise InspectionError('Invalid statistics output')
    previous = float('inf')
    for row in statements:
        if (not isinstance(row, dict) or not isinstance(row.get('query_id'), str)
                or not isinstance(row.get('query_text'), str) or len(row['query_text']) > 512
                or type(row.get('text_truncated')) is not bool
                or type(row.get('calls')) is not int or row['calls'] <= 0):
            raise InspectionError('Invalid statistics output')
        for key in ('total_exec_ms', 'mean_exec_ms'):
            value = row.get(key)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise InspectionError('Invalid statistics output')
        if row['total_exec_ms'] > previous:
            raise InspectionError('Invalid statistics ordering')
        previous = row['total_exec_ms']
    return data


def main():
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1] != '--stats'):
        print('Only --stats is supported', file=sys.stderr)
        return 2
    try:
        operation = inspect_workload_stats if len(sys.argv) == 2 else inspect_schema
        print(json.dumps(operation(), indent=2))
        return 0
    except InspectionError as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
