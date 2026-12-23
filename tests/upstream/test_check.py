import unittest
from check import audit, evidence, coverage, schema_evidence, FAMILIES


class Audit(unittest.TestCase):
    def test_parity_does_not_imply_source_coverage(self):
        report = coverage(458, 66, 111)
        self.assertIn('392/392', report)
        self.assertIn('lines: unmeasured', report)
        self.assertIn('branches: unmeasured', report)

    def test_schema_evidence(self):
        self.assertEqual(len(FAMILIES), 21)
        passed = {f'graphql.{family} {case}' for family in FAMILIES
                  for case in ('tree', 'rejection')}
        self.assertEqual(schema_evidence(passed), [])
        passed.remove('graphql.union extension rejection')
        self.assertEqual(schema_evidence(passed), ['union extension: missing or failed rejection'])
        passed.remove('graphql.union extension tree')
        self.assertEqual(len(schema_evidence(passed)), 2)
        passed.remove('graphql.member coordinate tree')
        passed.add('graphql.unknown coordinate tree')
        self.assertIn('member coordinate: missing or failed tree', schema_evidence(passed))

    def test_rejects_gaps(self):
        row = dict(id='ref_1', status='ported', tests=['graphql.ref_1'])
        def errors(rows):
            return audit({'ref_1'}, rows, {'graphql.ref_1'})
        self.assertFalse(errors([row]))
        for bad in [[], [row,row], [dict(row,id='unknown')], [dict(row,status='pending')],
                    [dict(row,status='excluded')], [dict(row,tests=['absent'])]]:
            self.assertTrue(errors(bad))
        self.assertFalse(evidence({'choices':[dict(name='graphql.ref_1', cached=False,
                                                    observation=dict(stop='Skipped',ran=0))]}))

if __name__ == "__main__":
    unittest.main()
