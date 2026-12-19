import sys
import unittest

from ask import assess, facts
from server import handle, triage


def sample(state=None, previous=None, restarts=0, conditions=None):
    return {'spec': {'containers': [{'name': 'worker', 'env': [{'value': 'PRIVATE'}]}]},
            'metadata': {'annotations': {'private': 'PRIVATE'}},
            'status': {'conditions': conditions or [], 'containerStatuses': [
                dict(name='worker', state=state or {}, restartCount=restarts, lastState=previous or {})]}}


class TestLens(unittest.TestCase):
    def test_crash(self):
        data = facts(sample({'waiting': {'reason': 'CrashLoopBackOff'}},
                            {'terminated': {'exitCode': 42}}, 3))
        self.assertEqual(data['exitCode'], 42)
        self.assertIn('Restart backoff', triage(data))

    def test_oom(self):
        self.assertIn('OOMKilled', triage(facts(sample({'waiting': {'reason': 'CrashLoopBackOff'}},
                                                       {'terminated': {'reason': 'OOMKilled'}}, 1))))

    def test_between_retries(self):
        data = facts(sample({'terminated': {'exitCode': 42}}, {'terminated': {'exitCode': 1}}, 2))
        self.assertEqual(data['exitCode'], 42)
        self.assertIn('Backoff is not confirmed', triage(data))

    def test_recovered(self):
        data = facts(sample({'running': {}}, {'terminated': {'exitCode': 42}}, 2))
        self.assertIn('Inconclusive', triage(data))

    def test_placement(self):
        condition = dict(type='PodScheduled', status='False', reason='Unschedulable',
                         message='0/1 nodes are available: Insufficient cpu. PRIVATE')
        data = facts(sample(conditions=[condition]))
        self.assertNotIn('PRIVATE', str(data))
        self.assertIn('insufficient CPU', triage(data))
        condition['message'] = 'untolerated taint'
        self.assertNotIn('CPU', triage(facts(sample(conditions=[condition]))))

    def test_unknown(self):
        self.assertIn('Inconclusive', triage(facts(sample())))
        self.assertNotIn('PRIVATE', str(facts(sample({'waiting': {'reason': 'PRIVATE'}}))))

    def test_container_selection(self):
        pod = sample()
        pod['spec']['containers'].append({'name': 'sidecar'})
        with self.assertRaises(ValueError):
            facts(pod)
        self.assertEqual(facts(pod, 'worker')['waiting'], 'Other')

    def test_no_other_tools_or_args(self):
        self.assertIn('error', handle(dict(id=1, method='tools/call', params={'name': 'delete'})))
        with self.assertRaises(ValueError):
            triage(dict(facts(sample()), command='delete'))

    def test_mcp_stdio(self):
        for reason in ('ImagePullBackOff', 'ErrImagePull'):
            data = facts(sample({'waiting': {'reason': reason}}))
            self.assertIn('Image pull failed', assess(data, [sys.executable, 'server.py']))


if __name__ == '__main__':
    unittest.main()
