// Optional offline comparison against a pinned local GraphQL.js checkout.
import { execFileSync, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { isDeepStrictEqual } from "node:util";
import { quote } from "./normalize.mjs";

const read = (file) => readFileSync(file, "utf8");
const command = (cmd, ...args) => execFileSync(cmd, args, { encoding: "utf8" }).trim();
const hash = (file) => createHash("sha256").update(readFileSync(file)).digest("hex");
const ref = resolve(process.argv[2]);
const revision = read("tests/upstream/REVISION").trim();
for (const inventory of ["SCHEMA_SHA256SUMS", "VALIDATION_SHA256SUMS", "ANALYSIS_SHA256SUMS"]) {
  for (const line of read("tests/upstream/" + inventory).trim().split("\n")) {
    const [expected, file] = line.split("  ");
    if (hash(join(ref, file)) !== expected) throw Error(`Expected ${file} from ${revision}`);
  }
}
const gql = await import(pathToFileURL(join(ref, "src/index.ts")));
if (gql.version !== "17.1.0") throw Error("Unexpected reference version");
const replay = process.argv[3] === "--replay" ? JSON.parse(read(process.argv[4])) : null;
const injected = replay?.injected ?? process.argv.includes("--inject");
const sources = readdirSync(".").filter((file) => file.endsWith(".blood") && file !== ".blood").sort();
const evaluator = "tests/analysis_evaluator_tests.blood";
const harness = "tests/upstream/analysis.blood.in";
const versions = {
  revision, graphql: gql.version, node: process.version, blood: command("blood", "-V"),
  driver: hash(import.meta.filename), quote: hash("tests/upstream/normalize.mjs"),
  harness: hash(harness), evaluator: hash(evaluator),
  library: createHash("sha256").update(sources.map(hash).join("")).digest("hex"),
};
const options = { maxWork: 10000, maxRecords: 10000, maxSpreads: 100, maxIssues: 1 };
if (replay && (!isDeepStrictEqual(versions, replay.versions) || !isDeepStrictEqual(options, replay.options))) {
  throw Error("Match the recorded reference, runtime, library, test sources and options before replay");
}

function corpus() {
  const cases = [];
  function add(id, sdl, operation, text, variables, data) {
    const schema = { name: id + ".graphqls", text: sdl };
    const doc = { name: id + ".graphql", text };
    cases.push({ id, schema, doc, operation, variables, data });
  }
  const viewer = "type Query { viewer: User } type User { id: ID! nickname: String }";
  const user = { "Query.viewer": { type: "User" }, "User.id": "u1", "User.nickname": null };
  const bool = [false, true];
  for (const variables of [{}, { show: false }, { show: true }]) {
    add("nullable_" + (variables.show ?? "default"), viewer, "Read", `
      query Read($show: Boolean! = false) {
        viewer { id } viewer @include(if: $show) { label: nickname }
      }`, variables, user);
  }
  for (const a of bool) for (const b of bool) {
    add(`spread_${a}_${b}`, viewer, "Read", `
      query Read($a: Boolean!, $b: Boolean!) {
        viewer { ...Card @include(if: $a) id ...Card @skip(if: $b) }
      } fragment Card on User { label: nickname }`, { a, b }, user);
  }
  for (const show of bool) for (const hide of bool) for (const detail of bool) {
    add(`nested_${show}_${hide}_${detail}`, viewer, "Read", `
      query Read($show: Boolean!, $hide: Boolean!, $detail: Boolean!) {
        viewer { ...Card @include(if: $show) }
      } fragment Card on User { ... @skip(if: $hide) { label: nickname @include(if: $detail) } }`,
      { show, hide, detail }, user);
  }
  const pets = `type Query { pet: Pet } union Pet = Dog | Cat
      type Dog { bark: String dogNote: Note } type Cat { meow: String catNote: Note }
      type Note { title: String text: String }`;
  for (const type of ["Dog", "Cat"]) for (const tagged of bool) {
    add(`branch_${type}_${tagged}`, pets, "Read", `
      query Read { pet { ${tagged ? "kind: __typename" : ""}
        ... on Dog { sound: bark item: dogNote { value: title } }
        ... on Cat { sound: meow item: catNote { value: text } }
      } }`, {}, {
        "Query.pet": { type }, "Dog.bark": "woof", "Cat.meow": "mew",
        "Dog.dogNote": { type: "Note" }, "Cat.catNote": { type: "Note" },
        "Note.title": "dog-title", "Note.text": "cat-text",
      });
  }
  for (const early of bool) {
    add("mutation_" + early, "type Query { id: ID } type Mutation { save: String! erase: String! }",
      "Write", "mutation Write($early: Boolean!) { a: save @include(if: $early) b: erase a: save }",
      { early }, { "Mutation.save": "saved", "Mutation.erase": "erased" });
  }
  return cases;
}

function reference(sample) {
  const calls = [];
  const schema = gql.buildSchema(new gql.Source(sample.schema.text, sample.schema.name));
  const result = gql.graphqlSync({
    schema, source: new gql.Source(sample.doc.text, sample.doc.name),
    variableValues: sample.variables, operationName: sample.operation,
    fieldResolver(_source, _args, _context, info) {
      const key = info.parentType.name + "." + info.fieldName;
      if (info.parentType === schema.getMutationType()) calls.push(key);
      if (!Object.hasOwn(sample.data, key)) throw Error("Missing fixture for " + key);
      const datum = sample.data[key];
      return datum?.type ? { __typename: datum.type } : datum;
    },
  });
  if (result.errors) return { errors: result.errors.map(String), calls };
  const rows = [];
  function visit(object, prefix) {
    for (const [key, value] of Object.entries(object)) {
      const path = prefix + key;
      if (value === null) rows.push([path, "null", ""]);
      else if (typeof value !== "object") rows.push([path, "value", value]);
      else {
        rows.push([path, "object", ""]);
        visit(value, path + ".");
      }
    }
  }
  visit(result.data, "");
  if (injected && sample.id === "nullable_true") rows.pop();
  return { rows, calls };
}

function nativeTest(sample, index) {
  const values = Object.entries(sample.variables).map(([name, value]) => {
    if (typeof value !== "boolean") throw Error("Expected Boolean assignment");
    return `    values.insert(${quote(name)}, ${value})`;
  });
  const fixtures = Object.entries(sample.data).map(([key, value]) => {
    const kind = value === null ? "null" : value.type ? "object" : "value";
    const text = value?.type ?? value ?? "";
    return `    data.insert(${quote(key)}, Datum { kind: ${quote(kind)}, text: ${quote(text)} })`;
  });
  const source = ({ name, text }) => `graphql.SourceInput { name: ${quote(name)}, text: ${quote(text)} }`;
  return `
test "analysis_diff_${index}" {
    let values = Map.new<str, bool>()
    let data = Map.new<str, Datum>()
${[...values, ...fixtures].join("\n")}
    let opts = Options { max_work: ${options.maxWork}, max_records: ${options.maxRecords},
                         max_spreads: ${options.maxSpreads}, max_issues: ${options.maxIssues} }
    let rows = compare_plan(${source(sample.schema)}, ${source(sample.doc)}, ${quote(sample.operation)}, values, data, opts)
    let line = std.json.encode(rows)
    line.push("\\n")
    provide { std.sys.Host } { std.sys.Stdio.write_out(std.bytes.of_str(line))? }
}
`;
}

function observed(result) {
  if (!result?.ran || result.stop !== "Complete") return { failure: result?.detail ?? "Missing result" };
  const rows = JSON.parse(result.stdout.split("\n", 1)[0]);
  const calls = rows.pop();
  return { rows, calls };
}

const cases = replay ? replay.failures.map(({ sample }) => sample) : corpus();
if (!cases.length || new Set(cases.map((sample) => sample.id)).size !== cases.length) {
  throw Error("Expected distinct comparison cases");
}
const dir = mkdtempSync(join(tmpdir(), "graphql-analysis-diff-"));
try {
  for (const file of sources) cpSync(file, join(dir, file));
  mkdirSync(join(dir, "tests"));
  cpSync(evaluator, join(dir, evaluator));
  writeFileSync(join(dir, "tests/analysis_diff_tests.blood"), read(harness) + cases.map(nativeTest).join(""));
  execFileSync("blood", ["check"], { cwd: dir, stdio: ["ignore", "ignore", "inherit"] });
  const run = spawnSync("blood", ["test", "--json", "--show-output", "-k", "analysis_diff_"], {
    cwd: dir, encoding: "utf8", maxBuffer: 10e6, env: { ...process.env, BLOOD_NO_VERDICT_CACHE: "1" },
  });
  if (run.error || !run.stdout) throw Error(run.error ?? run.stderr);
  const report = JSON.parse(run.stdout);
  if (report.refused) throw Error((run.stderr || run.stdout).slice(-2000));
  const results = new Map(report.choices.map((c) => [c.name, c.observation]));
  if (results.size !== cases.length) throw Error("Incomplete comparison run");
  const failures = [];
  for (const [i, sample] of cases.entries()) {
    const actual = { reference: reference(sample), blood: observed(results.get("graphql.analyze.analysis_diff_" + i)) };
    if (!isDeepStrictEqual(actual.reference, actual.blood)) {
      failures.push({ sample, actual });
      console.error(sample.id, JSON.stringify(actual));
    }
  }
  if (run.status !== 0 && !failures.length) throw Error("Unexpected native test failure");
  console.log(`analysis cases=${cases.length} unexpected=${failures.length}`);
  if (replay) {
    if (!isDeepStrictEqual(failures, replay.failures)) throw Error("Replay differs from saved observations");
    console.log("Reproduced recorded mismatches=" + failures.length);
  } else if (failures.length) {
    const record = { versions, base: command("git", "rev-parse", "HEAD"), options, injected, failures };
    mkdirSync("build", { recursive: true });
    writeFileSync("build/analysis-differential.json", JSON.stringify(record, null, 2) + "\n");
    process.exitCode = 1;
  }
} finally {
  rmSync(dir, { recursive: true, force: true });
}
