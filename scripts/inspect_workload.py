"""Read bounded schema metadata from the local synthetic target."""

import json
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

# Read the password from stdin, not an argument or environment visible to Docker.
CONNECTION = ('IFS= read -r PGPASSWORD; export PGPASSWORD; '
              'exec psql -X -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 '
              '-U querypilot_investigator_login -d querypilot_workload')


class InspectionError(Exception):
    """An inspection failed without exposing native command output."""


def inspect_schema():
    """Return metadata for the two fixed fixture tables; accept no SQL input."""
    password = os.environ.get('QUERYPILOT_INVESTIGATOR_PASSWORD', '')
    if not password or '\n' in password or '\r' in password:
        raise InspectionError('Investigator password missing or invalid')
    command = ['docker', 'compose', '-f', str(ROOT / 'compose.yaml'),
               '--env-file', str(ROOT / '.env'), 'exec', '-T', 'target',
               'sh', '-c', CONNECTION]
    try:
        result = subprocess.run(command, input=(password + '\n' + SQL).encode('utf-8'),
                                capture_output=True, cwd=ROOT, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InspectionError('Target inspection unavailable or timed out') from exc
    if result.returncode:
        raise InspectionError('Target inspection failed; native output suppressed')
    try:
        data = json.loads(result.stdout)
        if (not isinstance(data, dict) or data.get('database') != 'querypilot_workload'
                or data.get('user') != 'querypilot_investigator_login'
                or not isinstance(data.get('columns'), list)
                or not isinstance(data.get('indexes'), list)
                or not data['columns'] or len(data['columns']) > 100
                or len(data['indexes']) > 50):
            raise ValueError('Unexpected metadata')
    except (ValueError, UnicodeDecodeError) as exc:
        raise InspectionError('Invalid inspection output') from exc
    # Equal-to-limit results may have been clipped; do not imply completeness.
    data['possibly_truncated'] = (len(data['columns']) == 100 or len(data['indexes']) == 50
                                  or any(len(index.get('definition', '')) == 2048
                                         for index in data['indexes'] if isinstance(index, dict)))
    return data


def main():
    if len(sys.argv) != 1:
        print('No arguments are accepted', file=sys.stderr)
        return 2
    try:
        print(json.dumps(inspect_schema(), indent=2))
        return 0
    except InspectionError as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
