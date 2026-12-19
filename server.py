"""Stateless stdio MCP server. No cluster, files, subprocesses or model access."""
import json
import sys

REASONS = ['CrashLoopBackOff', 'ImagePullBackOff', 'ErrImagePull', 'Other']
FIELDS = {
    'waiting': {'type': 'string', 'enum': REASONS},
    'restarts': {'type': 'integer', 'minimum': 0},
    'exitCode': {'type': ['integer', 'null']},
    'placement': {'type': 'string', 'enum': ['unschedulable', 'cpu', 'other']},
    'terminated': {'type': 'boolean'},
    'oom': {'type': 'boolean'},
}
TOOL = dict(name='triage_pod', description='Interpret one container status and Pod scheduling condition.',
            inputSchema=dict(type='object', properties=FIELDS, required=list(FIELDS),
                             additionalProperties=False), annotations={'readOnlyHint': True})


def triage(f):
    if set(f) != set(FIELDS):
        raise ValueError('Unexpected fields')
    for key, schema in FIELDS.items():
        if 'enum' in schema and f[key] not in schema['enum']:
            raise ValueError('Unknown category')
    if (type(f['restarts']) is not int or f['restarts'] < 0 or type(f['terminated']) is not bool or type(f['oom']) is not bool
            or type(f['exitCode']) not in (int, type(None))):
        raise ValueError('Invalid status')
    if f['placement'] != 'other':
        if f['placement'] == 'cpu':
            return 'Scheduling blocked. The scheduler reported insufficient CPU. Compare the CPU request with node allocatable CPU and existing requests.'
        return 'Scheduling blocked. Inspect the scheduling condition for constraints, taints or capacity.'
    if f['waiting'] in ('ErrImagePull', 'ImagePullBackOff'):
        return 'Image pull failed. Check the image repository, tag, registry reachability and pull credentials. The status alone cannot distinguish them.'
    if f['waiting'] == 'CrashLoopBackOff':
        hint = ('The last termination was OOMKilled. Compare memory usage with limits.' if f['oom']
                else 'Inspect the previous container logs and entrypoint. The exit code alone cannot explain the cause.')
        return 'Restart backoff. ' + hint
    if f['terminated'] and f['restarts'] > 0 and f['exitCode'] not in (None, 0):
        return 'The container has restarted and is now terminated with a nonzero exit code. Inspect the last run and entrypoint. Backoff is not confirmed.'
    return 'Inconclusive. Check recent Pod conditions and events before drawing a conclusion.'


def handle(msg):
    method = msg.get('method')
    if 'id' not in msg:
        return
    reply = dict(jsonrpc='2.0', id=msg['id'])
    params = msg.get('params', {})
    if method == 'initialize':
        version = params.get('protocolVersion')
        if version not in ('2024-11-05', '2025-03-26', '2025-06-18', '2025-11-25'):
            version = '2025-06-18'
        reply['result'] = dict(protocolVersion=version, capabilities={'tools': {}},
                               serverInfo=dict(name='pod-lens', version='1.0.0'))
    elif method == 'ping':
        reply['result'] = {}
    elif method == 'tools/list':
        reply['result'] = {'tools': [TOOL]}
    elif method == 'tools/call' and params.get('name') == TOOL['name']:
        try:
            output = triage(params['arguments'])
            reply['result'] = dict(content=[dict(type='text', text=output)], isError=False)
        except (TypeError, KeyError, ValueError):
            reply['error'] = dict(code=-32602, message='Invalid facts')
    else:
        reply['error'] = dict(code=-32601, message='Unknown method or tool')
    return reply


if __name__ == '__main__':
    for line in sys.stdin:
        try:
            result = handle(json.loads(line))
        except (AttributeError, TypeError, ValueError):
            result = dict(jsonrpc='2.0', id=None, error=dict(code=-32600, message='Invalid request'))
        if result:
            print(json.dumps(result), flush=True)
