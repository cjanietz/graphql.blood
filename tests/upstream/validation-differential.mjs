// Optional, host-side comparison. The native package never imports a JS runtime.
import { execFileSync, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { isDeepStrictEqual } from "node:util";
import { quote } from "./normalize.mjs";

const read = (file) => readFileSync(file, "utf8");
const hash = (file) => createHash("sha256").update(readFileSync(file)).digest("hex");
const command = (cmd, ...args) => execFileSync(cmd, args, { encoding: "utf8" }).trim();
const ref = resolve(process.argv[2]);
const revision = read("tests/upstream/REVISION").trim();
for (const inventory of ["SCHEMA_SHA256SUMS", "VALIDATION_SHA256SUMS"]) {
  for (const line of read("tests/upstream/" + inventory).trim().split("\n")) {
    const [expected, file] = line.split("  ");
    if (hash(join(ref, file)) !== expected) throw Error(`Expected ${file} from ${revision}`);
  }
}
const gql = await import(pathToFileURL(join(ref, "src/index.ts")));
const skip = new Set([
  "DeferStreamDirectiveOnRootFieldRule", "DeferStreamDirectiveOnValidOperationsRule",
  "DeferStreamDirectiveLabelRule", "StreamDirectiveOnListFieldRule", "MaxIntrospectionDepthRule",
]);
const rules = gql.specifiedRules.filter((rule) => !skip.has(rule.name));
const byName = new Map(rules.map((rule) => [rule.name.slice(0, -4), rule]));
if (byName.size !== 27 || gql.version !== "17.1.0") throw Error("Unexpected reference or rule set");

const replay = process.argv[3] === "--replay" ? JSON.parse(read(process.argv[4])) : null;
const seed = replay?.seed ?? Number(process.argv[3] || 1701);
if (!Number.isSafeInteger(seed) || seed < 0 || seed > 0xffffffff) throw Error("Expected an unsigned 32-bit seed");
const injected = replay?.injected ?? process.argv.includes("--inject");
const sources = readdirSync(".").filter((file) => file.endsWith(".blood") && file !== ".blood").sort();
const versions = {
  revision, graphql: gql.version, node: process.version, blood: command("blood", "-V"),
  driver: hash(import.meta.filename), quote: hash("tests/upstream/normalize.mjs"),
  library: createHash("sha256").update(sources.map(hash).join("")).digest("hex"),
};
const options = {
  scalarPolicy: "Strict", maxIssues: 20, maxSpreads: 1000, maxFieldPairs: 5000,
  maxWork: 50000, rules: rules.map((rule) => rule.name),
};
if (replay && (!isDeepStrictEqual(versions, replay.versions) || !isDeepStrictEqual(options, replay.options))) {
  throw Error("Match the recorded reference, validator, driver, runtime versions and options before replay");
}

function corpus() {
  const cases = [];
  function add(id, sdl, operations, code = "", difference) {
    const schema = [{ name: "schema.graphqls", text: sdl }];
    const files = typeof operations === "string" ? [{ name: "query.graphql", text: operations }] : operations;
    const expected = { reference: !code && !difference, valid: !code, code };
    cases.push({ id, schema, files, expected, ...(difference && { difference }) });
  }

  // Read the native controls to keep the two corpora identical. Fail on any
  // renamed or unrecognized fixture instead of silently sampling fewer cases.
  const tests = read("tests/validation_rules_tests.blood");
  const sdl = tests.match(/schema_for\("([^"]+)"\)/)[1];
  const literal = String.raw`("(?:[^"\\]|\\.)*")`;
  const control = new RegExp(`test "validation (accepts|rejects|server) (\\w+)" \\{ rule\\(${literal}, ${literal}\\) \\}`, "g");
  const decode = (s) => JSON.parse(s).replaceAll("$$", "$");
  for (const [, kind, name, query, code] of tests.matchAll(control)) {
    if ((kind === "rejects") !== Boolean(decode(code))) throw Error("Wrong control sign for " + name);
    add(kind + "_" + name, sdl, decode(query), decode(code));
  }
  const client = new RegExp(`test "validation client ([^"]+)" \\{\\s+regression\\(${literal},\\s+${literal}, ${literal}\\)`, "g");
  for (const [, name, schema, query, code] of tests.matchAll(client)) {
    add("client_" + name.replaceAll(" ", "_"), decode(schema), decode(query), decode(code));
  }
  const ids = new Set(cases.map((sample) => sample.id));
  const controls = [...byName.keys()].flatMap((rule) => ["accepts_" + rule, "rejects_" + rule]);
  if (cases.length !== 62 || ids.size !== 62 ||
      [...controls, "server_Valid", "server_ValidSubscription"].some((id) => !ids.has(id))) {
    throw Error("Incomplete native control or client fixture inventory");
  }

  const choice = "input Choice @oneOf { id: ID name: String } type Query { lookup(v: Choice): ID }";
  const member = (type) => `query Q($key: ${type}) { lookup(v:{id:$key}) }`;
  add("oneof_required", choice, member("ID!"));
  add("oneof_null", choice, member("ID = null"), "VARIABLE_POSITION");
  add("oneof_default", choice, member('ID = "fallback"'), "",
      "The formal non-null position algorithm permits a non-null default of the compatible type.");
  add("block_string", "type Query { find(s: String): ID }", '{ find(s: """abc""") find(s: "abc") }', "",
      "Version 1 printing normalizes equal decoded string values.");
  const shared = [
    { name: "good.graphql", text: "query Good($id: ID!) { ...Card }" },
    { name: "bad.graphql", text: "query Bad($id: ID) { ...Card }" },
    { name: "card.graphql", text: "fragment Card on Query { viewer(id: $id) { name } }" },
  ];
  add("shared", sdl, shared, "VARIABLE_POSITION");
  add("shared_reversed", sdl, [...shared].reverse(), "VARIABLE_POSITION");

  let state = seed;
  const next = () => (state = (Math.imul(state, 1664525) + 1013904223) >>> 0);
  for (let i = 0; i < 32; i++) {
    const n = next() % 1000, m = n + 1;
    const values = i % 4 === 1 ? `${m}, ${n}` : `${n}, ${m}`;
    const token = i % 4 === 2 ? n + ".0" : n;
    const second = i % 4 === 3 ? "other: f" : "f";
    const query = `{ f(n:${n} x:{ids:[${n},${m}] flag:true}) ${second}(x:{flag:true ids:[${values}]} n:${token}) }`;
    add("seed_" + i, "input X { ids: [ID!] flag: Boolean } type Query { f(n: Float x: X): ID }", query,
        i % 4 === 1 || i % 4 === 2 ? "FIELD_CONFLICT" : "");
  }
  return cases;
}

function reference(sample) {
  const document = (files) => gql.concatAST(files.map(({ name, text }) => gql.parse(new gql.Source(text, name))));
  const schema = gql.buildASTSchema(document(sample.schema));
  const ast = document(sample.files);
  const errors = gql.validate(schema, ast, rules, { maxErrors: options.maxIssues });
  const result = {
    valid: errors.length === 0,
    errors: errors.map((e) => ({ message: e.message, locations: e.locations ?? [],
      files: e.nodes?.map((node) => node.loc?.source.name ?? "") ?? [] })),
  };
  if (sample.id.startsWith("rejects_")) {
    const rule = byName.get(sample.id.slice(8));
    result.targeted = gql.validate(schema, ast, [rule]).length > 0;
  }
  return result;
}

const harness = `namespace graphql

priv fn diff_origin(site: Origin) -> str {
    match site {
        .Synthetic => "synthetic",
        .Label { name } => name.clone(),
        .Source { name, span } => "$name:[\${span.start},\${span.end})"
    }
}

priv fn diff_report(r: DocumentReport) -> Vec<Vec<str>> {
    let rows: Vec<Vec<str>> = []
    for i in 0..r.issues().len() {
        let issue = r.issues()[i]
        let row: Vec<str> = [issue.code.clone(), diff_origin(issue.primary)]
        for site in issue.related { row.push(diff_origin(site)) }
        rows.push(move row)
    }
    move rows
}

priv fn diff_validate(sdl: Vec<SourceInput>, files: Vec<SourceInput>) -> Vec<Vec<str>> {
    let .Ok(sources) = load_sources(sdl, Options {}, 1) else { return [["SDL_PARSE_ERROR"]] }
    let .Ok(schema) = graphql.schema.compile(move sources, graphql.schema.CompileOptions {}) else {
        return [["SCHEMA_ERROR"]]
    }
    let .Ok(ops) = load_sources(files, Options {}, 1) else { return [["EXECUTABLE_PARSE_ERROR"]] }
    let opts = graphql.validate.Options {
        max_work: ${options.maxWork}, max_spreads: ${options.maxSpreads},
        max_field_pairs: ${options.maxFieldPairs}, max_issues: ${options.maxIssues}
    }
    match move index_documents(move ops, opts.max_spreads, opts.max_issues) {
        .Err(r) => diff_report(r),
        .Ok(index) => match move graphql.validate.document(schema.view(), .Indexed(index), opts) {
            .Ok(_) => [],
            .Err(r) => diff_report(r)
        }
    }
}
`;

function nativeTest({ schema, files }, index) {
  const argumentsFor = (inputs) => inputs.map(({ name, text }) =>
    `SourceInput { name: ${quote(name)}, text: ${quote(text)} }`).join(", ");
  return `
test "validation_diff_${index}" {
    let rows = diff_validate([${argumentsFor(schema)}], [${argumentsFor(files)}])
    let line = std.json.encode(rows)
    line.push("\\n")
    provide { std.sys.Host } { std.sys.Stdio.write_out(std.bytes.of_str(line))? }
}
`;
}

function compare(sample, result) {
  if (!result?.ran || result.stop !== "Complete") throw Error(result?.detail || "Missing native result");
  const errors = JSON.parse(result.stdout.split("\n", 1)[0]);
  const actual = { reference: reference(sample), blood: { valid: errors.length === 0, errors } };
  if (injected && sample.id === "seed_0") actual.reference.valid = !actual.reference.valid;
  const { expected } = sample;
  const matches = actual.reference.valid === expected.reference && actual.reference.targeted !== false &&
    actual.blood.valid === expected.valid && (!expected.code || errors.some(([code]) => code === expected.code));
  return { matches, actual };
}

const cases = replay ? replay.failures.map(({ sample }) => sample) : corpus();
if (!cases.length) throw Error("No saved mismatch to replay");
const dir = mkdtempSync(join(tmpdir(), "graphql-validation-diff-"));
try {
  for (const file of sources) cpSync(file, join(dir, file));
  mkdirSync(join(dir, "tests"));
  writeFileSync(join(dir, "tests/validation_diff_tests.blood"), harness + cases.map(nativeTest).join(""));
  execFileSync("blood", ["check"], { cwd: dir, stdio: ["ignore", "ignore", "inherit"] });
  const run = spawnSync("blood", ["test", "--json", "--show-output", "-k", "validation_diff_"], {
    cwd: dir, encoding: "utf8", maxBuffer: 10e6, env: { ...process.env, BLOOD_NO_VERDICT_CACHE: "1" },
  });
  if (run.status !== 0) throw Error((run.stderr || run.stdout || String(run.error)).slice(-2400));
  const results = new Map(JSON.parse(run.stdout).choices.map((c) => [c.name, c.observation]));
  if (results.size !== cases.length) throw Error("Incomplete comparison run");
  const failures = [];
  for (const [i, sample] of cases.entries()) {
    const { matches, actual } = compare(sample, results.get("graphql.validation_diff_" + i));
    if (!matches) {
      failures.push({ sample, actual });
      console.error(sample.id, JSON.stringify(actual));
    } else if (sample.difference) {
      console.log(`${sample.id}: reference rejects, validator accepts. ${sample.difference}`);
    }
  }
  const differences = cases.filter((s) => s.difference).length;
  console.log(`validation cases=${cases.length} seed=${seed} expected-differences=${differences} unexpected=${failures.length}`);
  if (replay) {
    if (!isDeepStrictEqual(failures, replay.failures)) throw Error("Replay differs from saved observations");
    console.log("Reproduced recorded mismatches=" + failures.length);
  } else if (failures.length) {
    const record = { versions, base: command("git", "rev-parse", "HEAD"), options, seed, injected, failures };
    mkdirSync("build", { recursive: true });
    writeFileSync("build/validation-differential.json", JSON.stringify(record, null, 2) + "\n");
    process.exitCode = 1;
  }
} finally {
  rmSync(dir, { recursive: true, force: true });
}
