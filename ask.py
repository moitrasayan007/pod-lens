"""Read one Pod, obtain a fixed MCP assessment and ask Docker Model Runner to explain."""
import argparse
import json
import re
import subprocess as sp
import sys
import signal
import tempfile
from server import REASONS

MODEL = 'ai/llama3.2:3B-Q4_K_M'
GATEWAY = ['docker', 'mcp', 'gateway', 'run', '--profile', 'pod-lens',
           '--watch=false', '--tools', 'triage_pod', '--log-calls=false']


def facts(pod, container=None):
    status = pod.get('status', {})
    names = [c['name'] for c in pod['spec']['containers']]
    if container is None and len(names) == 1:
        container = names[0]
    if container not in names:
        raise ValueError('Specify one regular container with --container')
    s = next((c for c in status.get('containerStatuses', []) if c['name'] == container), {})
    wait = s.get('state', {}).get('waiting', {}).get('reason')
    current = s.get('state', {}).get('terminated')
    last = current or s.get('lastState', {}).get('terminated', {})
    placement = 'other'
    for c in status.get('conditions', []):
        if (c['type'], c['status'], c.get('reason')) == ('PodScheduled', 'False', 'Unschedulable'):
            placement = 'cpu' if 'Insufficient cpu' in c.get('message', '') else 'unschedulable'
    return dict(terminated=bool(current), waiting=wait if wait in REASONS else 'Other', restarts=s.get('restartCount', 0),
                exitCode=last.get('exitCode'), oom=last.get('reason') == 'OOMKilled',
                placement=placement)


def assess(data, command=GATEWAY):
    with tempfile.TemporaryFile() as log, sp.Popen(command, stdin=sp.PIPE, stdout=sp.PIPE,
                                                    stderr=log, text=True) as proc:
        def rpc(number, method, params):
            msg = dict(jsonrpc='2.0', method=method, params=params)
            if number is not None:
                msg['id'] = number
            print(json.dumps(msg), file=proc.stdin, flush=True)
            if number is None:
                return
            for line in proc.stdout:
                if not line.startswith('{'):
                    continue
                response = json.loads(line)
                if response.get('id') == number:
                    if 'error' in response:
                        raise RuntimeError(response['error'])
                    return response['result']
            raise RuntimeError('Gateway closed before replying')
        def timeout(*_):
            raise RuntimeError('Gateway timed out')
        previous = signal.signal(signal.SIGALRM, timeout)
        signal.alarm(60)
        try:
            rpc(1, 'initialize', dict(protocolVersion='2025-06-18', capabilities={},
                                      clientInfo=dict(name='pod-lens', version='1.0')))
            rpc(None, 'notifications/initialized', {})
            tools = rpc(2, 'tools/list', {})['tools']
            if not any(t['name'] == 'triage_pod' for t in tools):
                raise RuntimeError('triage_pod unavailable. Check Docker MCP profile pod-lens.')
            result = rpc(3, 'tools/call', dict(name='triage_pod', arguments=data))
            if result.get('isError'):
                raise RuntimeError(result['content'])
            return result['content'][0]['text']
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
            proc.stdin.close()
            try:
                proc.wait(timeout=3)
            except sp.TimeoutExpired:
                proc.kill()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pod')
    p.add_argument('question', nargs='?', default='Why is this Pod stuck?')
    p.add_argument('--container')
    p.add_argument('--namespace', default='pod-lens')
    p.add_argument('--context', default='kind-pod-lens')
    p.add_argument('--kubeconfig', default='.local/reader')
    p.add_argument('--facts-only', action='store_true', help='Skip the model, keep MCP')
    args = p.parse_args()
    for value in (args.pod, args.namespace):
        if not re.fullmatch(r'[a-z0-9][a-z0-9.-]{0,252}', value):
            p.error('Invalid Kubernetes resource name')
    base = ['kubectl', '--kubeconfig', args.kubeconfig, '--context', args.context,
            '-n', args.namespace, '--request-timeout=10s']
    pod = json.loads(sp.check_output(base + ['get', 'pod', args.pod, '-o', 'json'], timeout=20))
    data = facts(pod, args.container)
    print('Observed:', json.dumps(data), flush=True)
    check = assess(data)
    print('MCP:', check, flush=True)
    if args.facts_only:
        return
    prompt = ('You are a Kubernetes tutor. Answer the question in at most three plain English '
              'sentences using only the observations and assessment. Give one read-only check. '
              'Do not suggest changes or commands. Never infer a root cause from exit codes. '
              'If scheduling is blocked, no node is assigned. Null means unknown. '
              'Observations: ' + json.dumps(data) + ' Assessment: ' + check +
              ' Question: ' + args.question[:500])
    answer = sp.check_output(['docker', 'model', 'run', MODEL, prompt], text=True,
                             stdin=sp.DEVNULL, timeout=180).strip()
    if not answer:
        raise RuntimeError('Empty model response')
    print('Local model (verify independently):', answer)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError, sp.SubprocessError) as err:
        sys.exit(str(err))
