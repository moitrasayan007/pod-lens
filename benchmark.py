"""Time real Pod Lens requests on macOS with one local llama-server."""
import csv
import io
import subprocess as sp
import sys
import time
from contextlib import redirect_stdout
from threading import Event, Thread
from unittest.mock import patch

import ask


def sample_rss():
    rows = sp.run(['ps', '-axo', 'rss=,comm='], capture_output=True,
                  text=True, check=True).stdout.splitlines()
    samples = [int(row.split()[0]) for row in rows if row.endswith('/llama-server')]
    if len(samples) > 1:
        raise RuntimeError('Expected only one llama-server')
    return samples[0] if samples else 0


def measure():
    stop = Event()
    samples = []
    errors = []

    def monitor():
        try:
            while not stop.is_set():
                samples.append(sample_rss())
                stop.wait(0.1)
        except Exception as exc:
            errors.append(exc)

    original = sp.check_output
    record = {}

    def timed(argv, **kwargs):
        if argv[:3] != ['docker', 'model', 'run']:
            return original(argv, **kwargs)
        watcher = Thread(target=monitor)
        watcher.start()
        try:
            start = time.perf_counter()
            result = original(argv, **kwargs)
            record['model_s'] = round(time.perf_counter() - start, 3)
            record['chars'] = len(result.strip())
            record['prompt'] = argv[-1]
            return result
        finally:
            stop.set()
            watcher.join()

    with redirect_stdout(io.StringIO()) as output, patch.object(sp, 'check_output', timed), \
            patch.object(sys, 'argv', ['ask.py', 'pending', 'What should I check first?']):
        start = time.perf_counter()
        ask.main()
        record['total_s'] = round(time.perf_counter() - start, 3)
    if errors:
        raise errors[0]
    if not samples or not max(samples) or '"placement": "cpu"' not in output.getvalue():
        raise RuntimeError('Missing llama-server or CPU scheduling evidence')
    record['peak_rss_mib'] = round(max(samples) / 1024, 1)
    return record


if __name__ == '__main__':
    if sys.platform != 'darwin':
        sys.exit('This sampler expects macOS ps and a host llama-server.')
    if sample_rss():
        sys.exit('Unload the test model first. Do not interrupt another server.')
    prompt = None
    writer = csv.DictWriter(sys.stdout, fieldnames=['run', 'model_s', 'total_s', 'chars', 'peak_rss_mib'])
    writer.writeheader()
    for label in ['unloaded'] + ['warm-{}'.format(i) for i in range(1, 6)]:
        data = measure()
        current = data.pop('prompt')
        if prompt is not None and current != prompt:
            sys.exit('Prompt changed during measurement')
        prompt = current
        writer.writerow(dict(run=label, **data))
        sys.stdout.flush()
