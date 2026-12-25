import unittest
from check import (audit, evidence, coverage, schema_evidence, printer_evidence,
                   FAMILIES, PRINTER_CASES)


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

    def test_printer_evidence(self):
        self.assertEqual(len(PRINTER_CASES), 43)
        names = {f'graphql.print.printer {case}' for case in PRINTER_CASES}
        self.assertEqual(printer_evidence(names), [])
        self.assertEqual(printer_evidence(names | {'graphql.print.printer extra'}),
                         ['printer: unlisted extra'])
        target = 'graphql.print.printer inclusive limits'
        names.remove(target)
        expected = ['printer: missing or failed inclusive limits']
        self.assertEqual(printer_evidence(names), expected)
        for stop, ran, cached in [('Skipped', 0, False), ('Failed', 1, False),
                                  ('Complete', 1, True), ('Complete', 0, False)]:
            with self.subTest(stop=stop, ran=ran, cached=cached):
                result = dict(name=target, cached=cached, observation=dict(stop=stop, ran=ran))
                self.assertEqual(printer_evidence(names | evidence({'choices': [result]})), expected)

    def test_parser_passes_cannot_replace_printer_results(self):
        row = dict(id='ref_1', status='ported', tests=['graphql.ref_1'])
        passed = {'graphql.ref_1'} | {f'graphql.print.printer {case}' for case in PRINTER_CASES}
        passed.remove('graphql.print.printer Profile bytes across syntax inputs')
        self.assertEqual(audit({'ref_1'}, [row], passed), [])
        self.assertEqual(printer_evidence(passed),
                         ['printer: missing or failed Profile bytes across syntax inputs'])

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
