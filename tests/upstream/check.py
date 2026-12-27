"""Audit mapped tests against independent upstream and grammar inventories."""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
# The upstream mappings do not include every local diagnostic and runtime test.
MIN_NATIVE_TESTS = 862


SDL_TYPES = ('schema', 'scalar', 'object', 'interface', 'union', 'enum', 'input', 'directive')
COORDINATES = ('type', 'member', 'argument', 'directive', 'directive argument')
FAMILIES = {f'{name} {form}' for name in SDL_TYPES for form in ('definition', 'extension')}
FAMILIES.update(f'{name} coordinate' for name in COORDINATES)

# Project-owned wire contracts stay independent of the pinned parser corpus.
PRINTER_CASES = {
    'version and options',
    'inclusive limits',
    'failure codes and origins',
    'scalar tokens',
    'rejects invalid tokens',
    'quoted scalars',
    'control ranges and escape budget',
    'decoded block strings',
    'ordered values and constants',
    'malformed value roles',
    'compact types',
    'malformed type wrappers',
    'type nesting ceiling',
    'structural comparison controls',
    'operation headers',
    'described declarations and defaults',
    'recursive constant positions',
    'ordered field syntax',
    'combined depth',
    'operation comparison controls',
    'fragment forms',
    'equivalent string positions',
    'malformed selections',
    'malformed definitions and spreads',
    'Profile bytes across syntax inputs',
    'Profile identity controls',
    'spread resolution without spans',
    'graph parity for duplicates and cycles',
    'exact operation selection',
    'sole and anonymous selection',
    'checks all definitions before selection',
    'first use across files and constructed graph',
    'first use identity controls',
    'current alias overrides stale spans',
    'external bindings stay separate',
    'independent spread budgets and retry',
    'definition separators and later failures',
    'suppressed failures still fail',
    'thousand fragment chain',
    'thousand fragment reprint',
    'repeated diamonds',
    'long escaped literal',
    'constructed depth ceiling',
}


def printer_evidence(passed):
    required = {f'graphql.print.printer {case}' for case in PRINTER_CASES}
    prefix = 'graphql.print.printer '
    actual = {name for name in passed if name.startswith(prefix)}
    return ([f'printer: missing or failed {name[len(prefix):]}' for name in sorted(required - actual)] +
            [f'printer: unlisted {name[len(prefix):]}' for name in sorted(actual - required)])


COMPILER_CASES = (
    'owned schema',
    'report origins',
    'inclusive budgets',
    'separate namespaces',
    'duplicate base declarations',
    'extension permutations',
    'all eight extension kinds',
    'invalid extension targets',
    'merged member conflicts',
    'duplicate extension byte positions',
    'root selection',
    'invalid roots',
    'ordered issue prefixes',
    'standard scalar identities',
    'reserved names',
    'merged type categories',
    'nested input and output types',
    'independent unresolved references',
    'ordered application lookups',
    'structural input metadata',
    'abstract declaration members',
    'Profile in both file orders',
    'Profile missing Post',
    'standard directives',
    'reconcile explicit standard directives',
    'merged directive applications',
    'directive use failures',
    'directive cycle witnesses',
    'directive cycles through referenced types',
    'metadata and deprecations',
    'required input deprecation',
    'complete introspection schema',
    'implicit field contexts',
    'numeric constants',
    'constant literal kinds',
    'defaults and list coercion',
    'input object keys and omissions',
    'innermost constant sites',
    'custom scalar checker',
    'opaque scalar paths',
    'OneOf declarations and extensions',
    'OneOf constants',
    'finite ordinary inputs',
    'finite OneOf choices',
    'omitted field defaults',
    'default chains and shared values',
    'explicit interface ancestors',
    'interface cycle witnesses',
    'merged interface fields and arguments',
    'interface wrapper covariance',
    'interface field deprecation',
    'sorted possible objects and overlap',
    'structural subtype across owners',
    'thousand input dependencies',
    'thousand input cycle',
    'thousand default dependencies',
    'thousand default cycle',
    'shared input diamonds',
    'shared default diamonds',
    'thousand input limits',
    'thousand default limits',
    'thousand default limits reversed',
    'interface comparison allowances',
    'omission and dependency allowances',
    'directive argument allowances',
)


VALIDATION_RULES = (
    'ExecutableDefinitions', 'KnownOperationTypes', 'UniqueOperationNames', 'LoneAnonymousOperation',
    'SingleFieldSubscriptions', 'KnownTypeNames', 'FragmentsOnCompositeTypes', 'VariablesAreInputTypes',
    'ScalarLeafs', 'FieldsOnCorrectType', 'UniqueFragmentNames', 'KnownFragmentNames',
    'NoUnusedFragments', 'PossibleFragmentSpreads', 'NoFragmentCycles', 'UniqueVariableNames',
    'NoUndefinedVariables', 'NoUnusedVariables', 'KnownDirectives', 'UniqueDirectivesPerLocation',
    'KnownArgumentNames', 'UniqueArgumentNames', 'ValuesOfCorrectType', 'ProvidedRequiredArguments',
    'VariablesInAllowedPosition', 'OverlappingFieldsCanBeMerged', 'UniqueInputFieldNames',
)
VALIDATION_REGRESSIONS = (
    'client nested aliases', 'client exclusive aliases', 'client exclusive wrappers',
    'client aliased introspection', 'client conditional root', 'client nullable OneOf member',
)
VALIDATION_CASES = (
    *(f'{outcome} {rule}' for rule in VALIDATION_RULES for outcome in ('accepts', 'rejects')),
    'server Valid', 'server ValidSubscription',
    *VALIDATION_REGRESSIONS,
    'both input owners',
    'malformed detached input',
    'synthetic graph sites',
    'inclusive base work',
    'detached depth ceiling',
    'complete executable collection',
    'roots and anonymous siblings',
    'reachability allowances',
    'disconnected fragments',
    'ordered prefixes',
    'declared field context',
    'detached live names',
    'wrapped output selections',
    'implicit field contexts',
    'fragment condition types',
    'applicability at each spread',
    'individual selection facts',
    'independent errors and positions',
    'literal boundaries',
    'coincident schema and operation excerpts',
    'supplied and omitted arguments',
    'precise directive locations',
    'nested inputs and singleton lists',
    'OneOf literal cardinality',
    'strict scalar checking is per call',
    'opaque literal records',
    'tooling records on shared extension',
    'independent variable declarations',
    'constant variable inputs',
    'variable reachability and join cost',
    'shared fragment operation positions',
    'structural variable wrapper compatibility',
    'immediate position defaults',
    'OneOf variable positions',
    'reviewed OneOf default exception',
    'merge considers the third occurrence',
    'merge retains compatible parent occurrences',
    'merge structural argument equality',
    'reviewed decoded block string merge',
    'exclusive branches compare shape',
    'nested shapes below exclusive lists',
    'merge conflicts across child paths',
    'abstract parents keep field identity',
    'merge comparison modes remain independent',
    'merge pair and work budgets',
    'applicable subscription roots',
    'subscription aliases and conditions',
    'Profile acceptance',
    'thousand fragment chain',
    'thousand fragment work',
    'thousand fragment chain reversed',
    'thousand fragment work reversed',
    'thousand fragment chain detached',
    'thousand fragment work detached',
    'empty fragment chain',
    'empty fragment work',
    'empty fragment chain reversed',
    'empty fragment work reversed',
    'empty fragment chain detached',
    'empty fragment work detached',
    'thousand fragment spread limit',
    'thousand fragment cycle',
    'thousand fragment cycle detached',
    'diamond work is bounded by the graph',
    'diamond work reversed',
    'diamond work detached',
    'lazy wide pair enumeration',
    'wide alias budgets',
    'wide alias work',
    'many independent keys',
    'deep comparison through child fragments',
    'deep comparison work limit',
    'deep comparison pair limit',
    'deep comparison conflict',
)


# Keep native plan contracts independent of the parser and validator
# inventories. Reference execution can only observe the active result.
ANALYSIS_CASES = {
    'operation plans': (
        'validated reader', 'header selection', 'sole and fresh limits',
    ),
    'dependencies': (
        'spread sites and definitions', 'variable links in shared fragment',
        'input positions and defaults', 'schema uses and explicit arguments',
        'scoped observations and origins',
    ),
    'response shapes': (
        'Profile acceptance', 'ordered field groups', 'linked syntax order',
        'finite wrapped results', 'intersecting branch conditions',
        'concrete field covariance', 'exclusive nested aliases',
        'discriminator coverage', 'subscription alias is not a discriminator',
    ),
    'selection conditions': (
        'symbolic inclusion', 'directive order and custom annotation',
        'repeated spread conditions', 'child guard isolation',
        'list parent relative presence', 'constant folds and common factors',
        'mutation encounter order', 'parent coverage through regrouped paths',
    ),
    'analysis limits': (
        'expression record charges', 'exact allowances and retry',
        'retained spread failure', 'concrete candidate allowances',
        'repeated contribution allowances', 'shared join allowances',
        'independent contribution allowances', 'thousand fragment chain indexed',
        'thousand fragment chain detached', 'thousand fragment limit indexed',
        'thousand fragment limit detached', 'diamonds indexed', 'diamonds detached',
        'complementary diamonds', 'independent diamonds', 'recursive aliases hit record limit',
    ),
}


IMPORT_CASES = (
    'named preflight',
    'exact JSON budgets',
    'invalid JSON',
    'ignored subtree limits',
    'duplicate decoded keys',
    'response envelopes',
    'partial and ambiguous responses',
    'schema record requirements',
    'snapshot source adapter',
    'kind and collection shapes',
    'all six definitions',
    'explicit operation roots',
    'member order and recursion',
    'directive locations',
    'declaration collisions',
    'complete type references',
    'contradictory wrapper and terminal',
    'wrapper limits',
    'truncated wrappers',
    'four default states',
    'invalid defaults',
    'escaped literal origins',
    'per constant limits',
    'typed default validation',
    'recursive inputs and defaults',
    'checker lifetime and opaque literals',
    'missing inner path on fourth record',
    'coverage and availability',
    'assumption order',
    'annotations without applications',
    'optional deprecations and reasons',
    'metadata consistency',
    'enforcement of effective metadata',
    'strict and compatible field flags',
    'strict and compatible input flags',
    'strict and compatible definition flags',
    'compatible structural boundaries',
    'canonical and supplied catalogs',
    'catalog conflicts and collisions',
    'advertised extra location',
    'older server normalizations',
    'older catalog near misses',
    'independent loads and lifetimes',
    'inherited interfaces and covariance',
    'possible type assertions',
    'shared inheritance and union rules',
    'Profile schema parity',
    'paired defaults and abstract metadata',
    'inclusive shared limits',
    'independent JSON and syntax caps',
    'aggregate omission and interface costs',
    'shallow input chain',
    'shallow input budget',
    'finite input cycle report',
    'default dependency chain',
    'default dependency budget',
    'default cycle report',
    'Unicode and CRLF related paths',
    'shared missing ranges and explicit null',
    'end of input and escaped keys',
    'structural heap replacement',
    'compiler heap replacement',
    'unresolved targets and SDL reports',
    'equal filenames and overlapping offsets',
    'documented default position and options',
    'Profile validation',
    'validation with effective flags',
    'omitted and filtered validation',
    'Profile analysis',
    'conditional abstract analysis',
    'root target diagnostics',
    'stop after first reference or constant limit',
    'inapplicable member properties',
    'ignored subtree Unicode and whitespace',
)


def import_evidence(report):
    return named_evidence(report, 'graphql.introspection.import ', 'import', IMPORT_CASES)


def analysis_evidence(report):
    cases = (name for group in ANALYSIS_CASES.values() for name in group)
    return named_evidence(report, 'graphql.analyze.analysis ', 'analysis', cases)


def validation_evidence(report):
    return named_evidence(report, 'graphql.validate.validation ', 'validation', VALIDATION_CASES)


def compiler_evidence(report):
    return named_evidence(report, 'graphql.schema.compiler ', 'compiler', COMPILER_CASES)


def named_evidence(report, prefix, label, cases):
    expected = Counter(cases)
    observed = Counter(c['name'][len(prefix):] for c in report['choices']
                       if c['name'].startswith(prefix))
    passed = evidence(report)
    errors = []
    for name in sorted(expected.keys() | observed.keys()):
        if not expected[name]:
            errors.append(f'{label}: unlisted {name}')
        elif expected[name] != 1 or observed[name] > 1:
            errors.append(f'{label}: duplicate {name}')
        elif prefix + name not in passed:
            errors.append(f'{label}: missing or failed {name}')
    return errors


def schema_evidence(passed):
    # Local test names encode the family and assertion type independently of upstream IDs.
    return [f'{family}: missing or failed {case}'
            for family in sorted(FAMILIES) for case in ('tree', 'rejection')
            if f'graphql.{family} {case}' not in passed]


def audit(ids, rows, passed):
    errors = []
    seen = set()
    for row in rows:
        key = row['id']
        if key in seen or key not in ids:
            errors.append(f'{key}: duplicate or unknown')
        seen.add(key)
        status = row['status']
        if status == 'excluded' and row.get('reason', '').strip() and key.startswith('ref_'):
            continue
        if key.startswith('ref_') and 'graphql.' + key not in row.get('tests', []):
            errors.append(f'{key}: expected its own native test')
        if status != 'ported' or not row.get('tests') or not set(row['tests']) <= passed:
            errors.append(f'{key}: {status}, missing evidence')
    return errors + sorted(ids - seen)


def evidence(report):
    return {c['name'] for c in report['choices']
            if c.get('observation', {}).get('stop') == 'Complete'
            and c['observation']['ran'] and not c['cached']}


def complete(report, passed):
    count = len(passed)
    return (report['ok'] and count >= MIN_NATIVE_TESTS and len(report['choices']) == count
            and all(report[k] == count for k in ('picked', 'executed', 'passed'))
            and all(report[k] == 0 for k in ('cached', 'skipped', 'failed', 'refused', 'omitted')))


def coverage(total, excluded, productions):
    applicable = total - excluded
    return (f'Inventory: {total}/{total} accounted ({excluded} excluded)\n'
            f'Applicable inputs: {applicable}/{applicable} passing\n'
            f'Grammar: {productions}/{productions} named productions with passing witnesses\n'
            'Production lines: unmeasured (no verified source counters)\n'
            'Production branches: unmeasured (no verified branch counters)')


def main():
    run = subprocess.run(
        ['blood', 'test', '--json', *sys.argv[1:]], env=dict(os.environ, BLOOD_NO_VERDICT_CACHE='1'),
        stdout=subprocess.PIPE)
    report = json.loads(run.stdout)
    passed = evidence(report)
    missing = schema_evidence(passed) + printer_evidence(passed) + compiler_evidence(report)
    missing.extend(validation_evidence(report))
    missing.extend(analysis_evidence(report))
    missing.extend(import_evidence(report))
    if missing:
        sys.exit('\n'.join(missing))
    if run.returncode or not complete(report, passed):
        sys.exit(f'Incomplete test execution ({len(passed)} distinct fresh results, '
                 f'expected at least {MIN_NATIVE_TESTS})')
    cases = [json.loads(line)['id'] for line in (ROOT/'inventory.jsonl').read_text().splitlines()]
    grammar = (ROOT/'productions.txt').read_text().splitlines()
    if len(cases) != len(set(cases)) or len(cases) != 458 or len(set(grammar)) != 111:
        sys.exit('Invalid inventory')
    rows = json.loads((ROOT/'manifest.json').read_text())
    errors = audit(set(cases + grammar), rows, passed)
    if errors:
        sys.exit('\n'.join(errors))
    excluded = sum(row['status']=='excluded' for row in rows)
    print(f'Native tests: {len(passed)} executed without cached verdicts')
    print(f'SDL families: {len(FAMILIES)}/21 with tree and rejection evidence')
    print(f'Printer cases: {len(PRINTER_CASES)}/{len(PRINTER_CASES)} passing')
    print(f'Schema compiler cases: {len(COMPILER_CASES)}/{len(COMPILER_CASES)} passing')
    print(f'Validation cases: {len(VALIDATION_CASES)} passing across {len(VALIDATION_RULES)} rule families')
    print(f'Analysis cases: {sum(map(len, ANALYSIS_CASES.values()))} passing across {len(ANALYSIS_CASES)} capabilities')
    print(f'Introspection import cases: {len(IMPORT_CASES)} passing')
    print(coverage(len(cases), excluded, len(grammar)))


if __name__ == '__main__':
    main()
