"""Create a one-hour lab reader kubeconfig without copying administrative credentials."""
import json
import os
from pathlib import Path
import subprocess as sp

os.umask(0o077)
ctx = 'kind-pod-lens'
base = ['kubectl', '--kubeconfig', '.local/config', '--context', ctx]
cluster = json.loads(sp.check_output(base + ['config', 'view', '--minify', '--raw',
                                             '-o', 'jsonpath={.clusters[0].cluster}']))
token = sp.check_output(base + ['-n', 'pod-lens', 'create', 'token', 'reader',
                                '--duration=1h'], text=True).strip()
cfg = {'apiVersion': 'v1', 'kind': 'Config', 'current-context': ctx,
       'clusters': [{'name': ctx, 'cluster': cluster}],
       'contexts': [{'name': ctx, 'context': {'cluster': ctx, 'user': 'reader'}}],
       'users': [{'name': 'reader', 'user': {'token': token}}]}
Path('.local/reader').write_text(json.dumps(cfg))
