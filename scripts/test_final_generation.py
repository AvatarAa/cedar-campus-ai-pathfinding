"""Focused generator contract tests; full 80-instance validation is separate."""
import copy, unittest
from generate_final_campus import make_graph, validate, requests, SIZES

class GenerationTests(unittest.TestCase):
    def test_sizes(self):
        for size in SIZES: self.assertEqual(len(make_graph(size)['nodes']),size)
    def test_reproducible(self):
        self.assertEqual(make_graph(),make_graph())
    def test_seed_changes_geometry(self):
        self.assertNotEqual(make_graph(seed=7)['nodes'],make_graph(seed=42)['nodes'])
    def test_topology_has_effect(self):
        a=make_graph(topology='looped'); b=make_graph(topology='bottleneck')
        self.assertEqual(a['nodes'],b['nodes'])
        self.assertNotEqual(a['edges'],b['edges'])
    def test_request_pairing(self):
        a=requests(132,7); b=requests(270,7)
        self.assertEqual(a[:50],b[:50]); self.assertEqual(len(b),100)
        self.assertEqual(len({(r['start'],r['goal']) for r in b}),100)
    def test_bad_weights_rejected(self):
        a=make_graph(); a['edges'][0]['cost_ms']=0
        with self.assertRaises(AssertionError): validate(a,270)
    def test_disconnected_rejected(self):
        a=make_graph(); target='X138'
        for e in a['edges']:
            if target in (e['from'],e['to']): e['open']=False
        with self.assertRaises(AssertionError): validate(a,270)
    def test_duplicate_rejected(self):
        a=make_graph(); a['nodes'][-1]['id']=a['nodes'][0]['id']
        with self.assertRaises(AssertionError): validate(a,270)

if __name__=='__main__': unittest.main(verbosity=2)
