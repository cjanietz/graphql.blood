// Compare the actual Blood wire text with independent GraphQL.js parses.
// The reference's formatter is not a byte oracle for persisted documents.
import { deepStrictEqual } from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { quote } from "./normalize.mjs";

function examples() {
  const cases = [];
  function add(op, input, fragments = []) {
    cases.push({ id: "wire_" + cases.length, op, args: [input], fragments });
  }
  add("parseValue", "[1.00e+3, -2E-09, -0, { x: $v }]");
  add("parseConstValue", '{ x: ["""one\r\n    two\r\n      three""", null] }');
  add("parseValue", '"\\u009F\\u0000😀\\"\\\\$"');
  add("parseType", "[ [ User! ]! ]!");
  add("parse",
    '"""Read""" query Pick("Key" $id: ID = null @key, $s: String = """hi""") @tag { on(id: $id) {} }',
  );
  const args = Array.from({ length: 64 }, (_, i) => `a${63 - i}: ${i}`);
  add("parse", `mutation Pick { z: save(${args.join(" ")}) @second @first a: erase }`);

  const defs = [
    '"""Info""" fragment Card on T @d { ...Name }',
    "fragment Details on T { ...Name }",
    "fragment Name on T { name }",
  ];
  const query = "query Pick { f { ... on T { ...Card @skip(if: true) } ...Details ...Card } }";
  for (const order of ["012", "021", "102", "120", "201", "210"]) {
    const input = [...order].map((i) => defs[i]).join("\n");
    add("parse",
      `query Other { id } ${input}\n${query} fragment Unused on T { id }`,
      ["Card", "Name", "Details"],
    );
  }
  return cases;
}

function nativeCase({ id, op, args: [input] }) {
  const [parse, print] = {
    parse: ["parse", 'operation(.Detached(t.root), .Named("Pick"), opts)'],
    parseValue: ["parse_value", "value(t.root, opts)"],
    parseConstValue: ["parse_const_value", "value(t.root, opts)"],
    parseType: ["parse_type", "type_ref(t.root, opts)"],
  }[op];
  return `
test "${id}" {
    let .Ok(t) = ${parse}(${quote(input)}) else { assert false
        return }
    let opts = graphql.print.Options {}
    let .Ok(text) = graphql.print.${print} else { assert false
        return }
    assert !text.is_empty()
    let line = std.json.encode(text)
    line.push("\\n")
    provide { std.sys.Host } { std.sys.Stdio.write_out(std.bytes.of_str(line))? }
}
`;
}

function syntax(parser, op, input) {
  const node = parser[op](input, { noLocation: true });
  // Leave the parser's strict notation and location snapshots untouched.
  return JSON.parse(JSON.stringify(node, (key, v) => key === "block" ? undefined : v));
}

function compare(parser, sample, text) {
  const expected = syntax(parser, sample.op, sample.args[0]);
  if (sample.op === "parse") {
    const find = (kind, name) =>
      expected.definitions.find((d) => d.kind === kind && d.name?.value === name);
    expected.definitions = [
      find("OperationDefinition", "Pick"),
      ...sample.fragments.map((name) => find("FragmentDefinition", name)),
    ];
  }
  deepStrictEqual(syntax(parser, sample.op, text), expected);
}

export async function comparePrinter(dir, ref, inject) {
  const parser = await import(join(ref, "src/language/parser.ts"));
  const cases = examples();
  writeFileSync(
    join(dir, "tests/wire_tests.blood"),
    "namespace graphql\n" + cases.map(nativeCase).join(""),
  );
  const run = spawnSync("blood", ["test", "--json", "--show-output", "-k", "wire_"], {
    cwd: dir,
    encoding: "utf8",
    maxBuffer: 10e6,
    env: { ...process.env, BLOOD_NO_VERDICT_CACHE: "1" },
  });
  const failures = [];
  let output = run.stderr;
  try {
    const report = JSON.parse(run.stdout);
    const results = new Map(report.choices.map((c) => [c.name, c.observation]));
    for (const sample of cases) {
      const result = results.get("graphql." + sample.id);
      let text;
      try {
        if (result?.stop !== "Complete" || !result.ran)
          throw Error(result?.detail || "No completed run");
        text = JSON.parse(result.stdout.split("\n", 1)[0]);
        if (inject && sample.id === "wire_0") text = text.replace("1.00e+3", "1000.0");
        compare(parser, sample, text);
      } catch (error) {
        failures.push({ ...sample, text });
        output += `\n${sample.id} ${error.message}\n`;
      }
    }
    if (run.status !== 0 || !report.ok || report.passed !== cases.length) {
      output += JSON.stringify(report.refusals);
      if (!failures.length) failures.push(...cases);
    }
  } catch (error) {
    failures.push(...cases);
    output += error.message + "\n" + run.stdout;
  }
  output += `Printer comparisons: ${cases.length - failures.length}/${cases.length}\n`;
  return { failures, output };
}
