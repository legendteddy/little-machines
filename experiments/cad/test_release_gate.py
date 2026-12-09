import unittest
from copy import deepcopy
from release_gate import gate

class GateTests(unittest.TestCase):
    def setUp(self):
        self.report={'reference_audit':{'errors':0,'fixes':0},'output_audit':{'errors':0,'fixes':0},'reference_units':4,'output_units':4,'reference_types':{'LINE':1},'output_types':{'LINE':1},'reference_layers':['0'],'output_layers':['0'],'geometry_mismatches':{},'missing_or_changed_type_by_handle':{},'matched_handle_layer_mismatches':0}
    def test_matching_limited_checks(self):
        self.assertEqual(gate(self.report),[])
    def test_each_defect_blocks(self):
        for field,value in [('output_audit',{'errors':0,'fixes':1}),('output_units',1),('output_types',{}),('output_layers',[]),('geometry_mismatches',{'SPLINE':1}),('missing_or_changed_type_by_handle',{'LIGHT':1}),('matched_handle_layer_mismatches',1)]:
            with self.subTest(field=field):
                r=deepcopy(self.report);r[field]=value
                self.assertTrue(gate(r))
    def test_missing_evidence_fails_closed(self):
        del self.report['output_audit']
        with self.assertRaises(KeyError): gate(self.report)

if __name__=='__main__': unittest.main()
