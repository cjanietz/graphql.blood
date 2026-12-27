import unittest
from check import (audit, complete, evidence, coverage, MIN_NATIVE_TESTS, schema_evidence, printer_evidence,
                   compiler_evidence, FAMILIES, PRINTER_CASES, COMPILER_CASES,
                   validation_evidence, VALIDATION_RULES, VALIDATION_CASES, VALIDATION_REGRESSIONS,
                   analysis_evidence, ANALYSIS_CASES, import_evidence, IMPORT_CASES)


class Audit(unittest.TestCase):
    def test_import_controls(self):
        self.assertEqual(len(set(IMPORT_CASES)), 74)
        prefix = 'graphql.introspection.import '
        rows = [dict(name=prefix + name, cached=False, observation=dict(stop='Complete', ran=1))
                for name in IMPORT_CASES]
        compiler = [dict(rows[0], name='graphql.schema.compiler ' + name)
                    for name in COMPILER_CASES]
        self.assertEqual(import_evidence(dict(choices=compiler + rows)), [])
        target = rows.pop(0)
        name = target['name'][len(prefix):]
        missing = [f'import: missing or failed {name}']
        for damaged, expected in [
                ([], missing),
                ([target, target], [f'import: duplicate {name}']),
                ([target, dict(target, name=prefix + 'extra')], ['import: unlisted extra']),
                ([dict(target, cached=True)], missing),
                ([dict(target, observation=dict(stop='Skipped', ran=0))], missing),
                ([dict(target, observation=dict(stop='Failed', ran=1))], missing),
                ([dict(target, observation=dict(stop='Complete', ran=0))], missing)]:
            with self.subTest(damaged=damaged):
                report = dict(choices=compiler + rows + damaged)
                self.assertEqual(compiler_evidence(report), [])
                self.assertEqual(import_evidence(report), expected)

    def test_analysis_controls(self):
        prefix = 'graphql.analyze.analysis '
        names = [name for cases in ANALYSIS_CASES.values() for name in cases]
        self.assertEqual(len(ANALYSIS_CASES), 5)
        self.assertEqual(len(set(names)), 41)
        rows = [dict(name=prefix + name, cached=False, observation=dict(stop='Complete', ran=1))
                for name in names]
        validators = [dict(rows[0], name='graphql.validate.validation ' + name) for name in VALIDATION_CASES]
        self.assertEqual(analysis_evidence(dict(choices=rows + validators)), [])
        extra = dict(rows[0], name=prefix + 'extra')
        self.assertEqual(analysis_evidence(dict(choices=rows + [extra])), ['analysis: unlisted extra'])
        for group, cases in ANALYSIS_CASES.items():
            with self.subTest(capability=group):
                name = cases[0]
                target = dict(rows[0], name=prefix + name)
                remaining = [row for row in rows if row != target] + validators
                self.assertEqual(validation_evidence(dict(choices=remaining)), [])
                missing = [f'analysis: missing or failed {name}']
                self.assertEqual(analysis_evidence(dict(choices=remaining)), missing)
                self.assertEqual(analysis_evidence(dict(choices=rows + [target])), [f'analysis: duplicate {name}'])
                for stop, ran, cached in [('Skipped', 0, False), ('Failed', 1, False),
                                          ('Complete', 1, True), ('Complete', 0, False)]:
                    result = dict(target, cached=cached, observation=dict(stop=stop, ran=ran))
                    self.assertEqual(analysis_evidence(dict(choices=remaining + [result])), missing)

    def test_validation_controls(self):
        self.assertEqual(len(set(VALIDATION_RULES)), 27)
        self.assertEqual(len(set(VALIDATION_REGRESSIONS)), 6)
        self.assertEqual(len(set(VALIDATION_CASES)), 136)
        prefix = 'graphql.validate.validation '
        rows = [dict(name=prefix + name, cached=False, observation=dict(stop='Complete', ran=1))
                for name in VALIDATION_CASES]
        self.assertEqual(validation_evidence(dict(choices=rows)), [])
        extra = dict(rows[0], name=prefix + 'extra')
        self.assertEqual(validation_evidence(dict(choices=rows + [extra])), ['validation: unlisted extra'])
        for rule in VALIDATION_RULES:
            for kind in ('accepts', 'rejects'):
                name = f'{kind} {rule}'
                other = [r for r in rows if r['name'] != prefix + name]
                missing = [f'validation: missing or failed {name}']
                self.assertEqual(validation_evidence(dict(choices=other)), missing)
                target = dict(rows[0], name=prefix + name)
                self.assertEqual(validation_evidence(dict(choices=rows + [target])),
                                 [f'validation: duplicate {name}'])
                for stop, ran, cached in [('Skipped', 0, False), ('Failed', 1, False),
                                          ('Complete', 1, True), ('Complete', 0, False)]:
                    result = dict(target, cached=cached, observation=dict(stop=stop, ran=ran))
                    self.assertEqual(validation_evidence(dict(choices=other + [result])), missing)

    def test_compiler_evidence(self):
        self.assertEqual(len(COMPILER_CASES), 65)
        prefix = 'graphql.schema.compiler '
        rows = [dict(name=prefix + name, cached=False, observation=dict(stop='Complete', ran=1))
                for name in COMPILER_CASES]
        self.assertEqual(compiler_evidence(dict(choices=rows)), [])
        extra = dict(rows[0], name=prefix + 'extra')
        self.assertEqual(compiler_evidence(dict(choices=rows + [extra])), ['compiler: unlisted extra'])
        target = rows.pop(0)
        name = target['name'][len(prefix):]
        missing = [f'compiler: missing or failed {name}']
        self.assertEqual(compiler_evidence(dict(choices=rows)), missing)
        self.assertEqual(compiler_evidence(dict(choices=rows + [target, target])),
                         [f'compiler: duplicate {name}'])
        for stop, ran, cached in [('Skipped', 0, False), ('Failed', 1, False),
                                  ('Complete', 1, True), ('Complete', 0, False)]:
            with self.subTest(stop=stop, ran=ran, cached=cached):
                result = dict(target, cached=cached, observation=dict(stop=stop, ran=ran))
                self.assertEqual(compiler_evidence(dict(choices=rows + [result])), missing)

    def test_syntax_evidence_cannot_replace_compiler_results(self):
        ids = {'ref_1', 'Document'}
        rows = [dict(id=key, status='ported', tests=['graphql.ref_1']) for key in ids]
        names = {'graphql.ref_1'}
        names.update(f'graphql.{family} {case}' for family in FAMILIES for case in ('tree', 'rejection'))
        names.update('graphql.print.printer ' + case for case in PRINTER_CASES)
        names.update('graphql.schema.compiler ' + case for case in COMPILER_CASES)
        names.remove('graphql.schema.compiler Profile in both file orders')
        report = dict(choices=[dict(name=name, cached=False, observation=dict(stop='Complete', ran=1))
                               for name in names])
        passed = evidence(report)
        self.assertEqual(audit(ids, rows, passed), [])
        self.assertEqual(schema_evidence(passed) + printer_evidence(passed), [])
        self.assertEqual(compiler_evidence(report), ['compiler: missing or failed Profile in both file orders'])

    def test_parity_does_not_imply_source_coverage(self):
        report = coverage(458, 66, 111)
        self.assertIn('392/392', report)
        self.assertIn('lines: unmeasured', report)
        self.assertIn('branches: unmeasured', report)
        self.assertNotIn('0.0.20', report)

    def test_receipt_requires_fresh_unique_results(self):
        n = MIN_NATIVE_TESTS
        rows = [dict(name=f'graphql.sample {i}', cached=False, observation=dict(stop='Complete', ran=1))
                for i in range(n)]
        report = dict(ok=True, choices=rows, picked=n, executed=n, passed=n,
                      skipped=0, failed=0, cached=0, refused=0, omitted=0)
        self.assertTrue(complete(report, evidence(report)))
        for change in (dict(choices=rows[:-1], picked=n-1, executed=n-1, passed=n-1),
                       dict(choices=rows + [rows[0]]), dict(executed=n-1),
                       dict(choices=rows[:-1] + [dict(rows[-1], cached=True)]),
                       dict(cached=1), dict(skipped=1),
                       dict(failed=1), dict(refused=1), dict(omitted=1), dict(ok=False)):
            with self.subTest(change=change):
                damaged = dict(report, **change)
                self.assertFalse(complete(damaged, evidence(damaged)))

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
