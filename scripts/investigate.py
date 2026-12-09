"""Bounded investigation control flow; adapters and tools are supplied by callers."""

import json
import math
import time


class InvestigationError(Exception):
    """A request or tool result cannot safely continue the investigation."""


def dispatch(name, arguments, tools, *, timeout_seconds=None):
    """Validate an allowlisted operation before invoking a supplied callable."""
    if not isinstance(arguments, dict):
        raise InvestigationError('Invalid tool arguments')
    if name in ('inspect_schema', 'inspect_workload_stats'):
        if arguments:
            raise InvestigationError('Invalid tool arguments')
        args = ()
    elif name == 'inspect_plan':
        if set(arguments) != {'query_name'} or arguments['query_name'] not in ('Q1', 'Q2', 'Q3'):
            raise InvestigationError('Invalid tool arguments')
        args = (arguments['query_name'],)
    else:
        raise InvestigationError('Unknown tool')
    if name not in tools or not callable(tools[name]):
        raise InvestigationError('Tool unavailable')
    try:
        result = (tools[name](*args) if timeout_seconds is None else
                  tools[name](*args, timeout_seconds=timeout_seconds))
        encoded = json.dumps(result, allow_nan=False)
    except Exception as exc:
        raise InvestigationError('Tool failed or returned invalid data') from exc
    if len(encoded.encode('utf-8')) > 16384:
        raise InvestigationError('Tool result exceeds size limit')
    return result


def investigate(model, tools, *, max_turns=12, max_tool_calls=10, timeout_seconds=120, clock=time.monotonic):
    """Run model.next_step(history) against validated tools with bounded iterations.

    Time is checked between operations; adapters must enforce their own timeouts.
    Model and tool output are data, and no history is printed or persisted here.
    """
    if (type(max_turns) is not int or type(max_tool_calls) is not int
            or max_turns < 1 or max_tool_calls < 0
            or type(timeout_seconds) not in (int, float)
            or not math.isfinite(timeout_seconds) or timeout_seconds <= 0):
        raise ValueError('Invalid investigation budget')
    deadline = clock() + timeout_seconds
    history = []
    calls = 0
    for turn in range(max_turns):
        if clock() >= deadline:
            return {'status': 'time_limit', 'turns': turn, 'tool_calls': calls}
        try:
            remaining = deadline - clock()
            if remaining <= 0:
                return {'status': 'time_limit', 'turns': turn, 'tool_calls': calls}
            finalizing = calls >= max_tool_calls or turn == max_turns - 1
            step = model.next_step(history.copy(), remaining_tool_calls=max_tool_calls - calls,
                                   finalizing=finalizing, timeout_seconds=remaining)
        except Exception:
            if clock() >= deadline:
                return {'status': 'time_limit', 'turns': turn + 1, 'tool_calls': calls}
            return {'status': 'model_error', 'turns': turn + 1, 'tool_calls': calls}
        if clock() >= deadline:
            return {'status': 'time_limit', 'turns': turn + 1, 'tool_calls': calls}
        if not isinstance(step, dict):
            return {'status': 'invalid_step', 'turns': turn + 1, 'tool_calls': calls}
        if step.get('type') == 'finish':
            conclusion = step.get('conclusion')
            if not isinstance(conclusion, str) or not conclusion or len(conclusion) > 4000:
                return {'status': 'invalid_step', 'turns': turn + 1, 'tool_calls': calls}
            return {'status': 'finished', 'conclusion': conclusion, 'turns': turn + 1, 'tool_calls': calls}
        if step.get('type') != 'tool_call':
            return {'status': 'invalid_step', 'turns': turn + 1, 'tool_calls': calls}
        if finalizing:
            return {'status': 'finalization_error', 'turns': turn + 1, 'tool_calls': calls}
        calls += 1
        try:
            remaining = deadline - clock()
            if remaining <= 0:
                return {'status': 'time_limit', 'turns': turn + 1, 'tool_calls': calls - 1}
            result = dispatch(step.get('name'), step.get('arguments'), tools, timeout_seconds=remaining)
        except InvestigationError:
            if clock() >= deadline:
                return {'status': 'time_limit', 'turns': turn + 1, 'tool_calls': calls}
            return {'status': 'tool_error', 'turns': turn + 1, 'tool_calls': calls}
        if clock() >= deadline:
            return {'status': 'time_limit', 'turns': turn + 1, 'tool_calls': calls}
        history.append({'name': step['name'], 'arguments': step['arguments'], 'result': result})
    return {'status': 'turn_limit', 'turns': max_turns, 'tool_calls': calls}
