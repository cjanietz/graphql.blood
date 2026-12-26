// Compare snapshots generated in memory by pinned GraphQL.js with the public
// Blood importer. Replay reads the recorded JSON, without a producer or server.
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { isDeepStrictEqual, parseArgs } from "node:util";
import { quote } from "./normalize.mjs";

const { values, positionals } = parseArgs({
  options: { inject: { type: "boolean" }, replay: { type: "string" }, output: { type: "string" } },
  allowPositionals: true,
});
const revision = readFileSync("tests/upstream/REVISION", "utf8").trim();
const hash = (file) => createHash("sha256").update(readFileSync(file)).digest("hex");
const output = values.output ?? "build/introspection-differential.json";
const full = {
  descriptions: true, schemaDescription: true, specifiedByUrl: true, directiveIsRepeatable: true,
  inputValueDeprecation: true, experimentalDirectiveDeprecation: true, oneOf: true, typeDepth: 16,
};
const profile = `type Query { user(id: ID!): User }
type User { name: String! }
extend type User { nickname: String posts(first: Int!): [Post!]! }
type Post { title: String! }`;
const metadata = `input Key @oneOf { id: ID slug: String }
directive @tag repeatable on FIELD
type Query { lookup(key: Key, old: ID @deprecated): ID }`;
const deep = "type Query { nested: [[[[[ID!]!]!]!]!] }";
const coordinates = [
  "Query.user", "Query.user(id:)", "User.name", "User.nickname", "User.posts", "User.posts(first:)", "Post.title",
  "Key.isOneOf", "@tag.isRepeatable", "Query.lookup(old:)", "Query.nested",
  "assumptions", "unsupportedLocations", "normalizations", "inclusionVerified",
];

async function reference(root) {
  for (const inventory of ["SCHEMA_SHA256SUMS", "INTROSPECTION_SHA256SUMS"]) {
    for (const line of readFileSync("tests/upstream/" + inventory, "utf8").trim().split("\n")) {
      const [expected, file] = line.split("  ");
      if (hash(join(root, file)) !== expected) throw Error(`Expected ${file} from ${revision}`);
    }
  }
  return import(pathToFileURL(join(root, "src/index.ts")));
}

function legacy(data) {
  const descriptor = (name) => data.__schema.types.find((t) => t.name === name);
  const old = data.__schema.directives.find((d) => d.name === "deprecated");
  old.locations = old.locations.filter((loc) => loc !== "DIRECTIVE_DEFINITION");
  old.args[0].type = old.args[0].type.ofType;
  const directive = descriptor("__Directive");
  directive.fields = directive.fields.filter((f) => !["isDeprecated", "deprecationReason"].includes(f.name));
  const locations = descriptor("__DirectiveLocation");
  locations.enumValues = locations.enumValues.filter((v) => v.name !== "FRAGMENT_VARIABLE_DEFINITION");
  for (const name of ["__Schema", "__Type", "__Field", "__Directive"]) {
    for (const f of descriptor(name).fields) {
      const arg = f.args.find((a) => a.name === "includeDeprecated");
      if (!arg) continue;
      if (name === "__Schema") f.args = [];
      else arg.type = arg.type.ofType;
    }
  }
}

function omittedFlags({ __schema: s }) {
  const inputs = (args) => args.filter((arg) => arg.isDeprecated === undefined).length;
  let count = 0;
  for (const d of s.directives) count += Number(d.isRepeatable === undefined) + inputs(d.args);
  for (const type of s.types) {
    if (type.kind === "INPUT_OBJECT" && type.isOneOf === undefined) count++;
    for (const f of type.fields ?? []) count += Number(f.isDeprecated === undefined) + inputs(f.args);
    count += inputs(type.inputFields ?? []);
  }
  return count;
}

function observe(gql, data, older) {
  const schema = gql.buildClientSchema(data);
  const field = (type, key) => schema.getType(type)?.getFields()[key];
  const argument = (type, key, name) => field(type, key)?.args.find((arg) => arg.name === name);
  const describe = (d, input = false) => !d ? "-" : String(d.type) + (input && gql.isRequiredArgument(d) ? " required" : "");
  const old = argument("Query", "lookup", "old");
  const extra = data.__schema.types.find((t) => t.name === "__DirectiveLocation")
    .enumValues.filter((v) => v.name === "FRAGMENT_VARIABLE_DEFINITION").length;
  const rows = [
    describe(field("Query", "user")), describe(argument("Query", "user", "id"), true),
    describe(field("User", "name")), describe(field("User", "nickname")), describe(field("User", "posts")),
    describe(argument("User", "posts", "first"), true), describe(field("Post", "title")),
    schema.getType("Key")?.isOneOf ?? "-", schema.getDirective("tag")?.isRepeatable ?? "-",
    old ? old.deprecationReason ?? "active" : "-", describe(field("Query", "nested")),
    omittedFlags(data), extra, older ? 10 : 0, false,
  ];
  return Object.fromEntries(coordinates.map((name, i) => [name, String(rows[i])]));
}

function corpus(gql) {
  const cases = [];
  function add(id, sdl, options, mode, reason, code, transform) {
    const schema = gql.buildSchema(sdl);
    let query = gql.getIntrospectionQuery(options);
    if (transform === "filter") query = query.replaceAll("args(includeDeprecated: true)", "args");
    const result = gql.graphqlSync({ schema, source: query });
    assert.equal(result.errors, undefined);
    const data = result.data;
    const older = transform === "legacy";
    if (older) legacy(data);
    let observed;
    if (code === "INTROSPECTION_TRUNCATED_TYPE") {
      assert.throws(() => gql.buildClientSchema(data), /Decorated type deeper than introspection query/);
      observed = { truncated: true };
    } else {
      observed = observe(gql, data, older);
      if (sdl === profile) assert.equal(observed["User.posts"], "[Post!]!");
      if (sdl === metadata) {
        assert.equal(observed["Key.isOneOf"], String(!!options.oneOf));
        assert.equal(observed["@tag.isRepeatable"], String(!!options.directiveIsRepeatable));
        assert.equal(observed["Query.lookup(old:)"], transform === "filter" || !options.inputValueDeprecation
          ? "-" : "No longer supported");
      }
    }
    const input = JSON.stringify(id === "profile_full" ? { data } : data);
    const expected = code ? { code } : structuredClone(observed);
    cases.push({ id, sdl, options, query, transform, input, mode, reason, reference: observed, expected });
  }
  add("profile_full", profile, full, "Strict", "Preserve the producer's extra location as a notice only.");
  add("metadata_full", metadata, full, "Strict", "Complete OneOf, repeatability and deprecation data.");
  add("metadata_default", metadata, {}, "Strict", "Missing flags require explicit compatibility.", "INTROSPECTION_MISSING_FEATURE");
  add("metadata_compatible", metadata, {}, "Compatible", "False assumptions cannot restore a filtered argument.");
  add("metadata_filtered", metadata, full, "Strict", "Selection removed deprecated arguments without omitting flags.", undefined, "filter");
  add("deep_full", deep, full, "Strict", "All ten wrappers are available.");
  for (const mode of ["Strict", "Compatible"]) {
    add("shallow_" + mode, deep, { ...full, typeDepth: 9 }, mode, "The tenth link was not selected.", "INTROSPECTION_TRUNCATED_TYPE");
    add("legacy_" + mode, profile, full, mode, "The older server has ten differences from the canonical catalog.",
      mode === "Strict" ? "BUILTIN_CONFLICT" : undefined, "legacy");
  }
  if (values.inject) cases[0].expected["User.posts"] = "[Post]";
  return cases;
}

const harness = String.raw`namespace graphql

priv fn describe(found: Option<graphql.schema.Declaration>) -> str {
    let .Some(d) = found else { return "-" }
    let .Some(t) = d.type_ref() else { return "untyped" }
    let text = t.text()
    if d.required() == .Some(true) { text.push(" required") }
    move text
}

priv fn inspect_json(move input: str, mode: graphql.introspection.Mode) -> Vec<str> {
    let source = SourceInput { name: "response.json", text: move input }
    let options = graphql.introspection.Options { mode }
    let s = match move graphql.introspection.load(source, options) {
        .Err(r) => return ["error", r.issues()[0].code.clone()],
        .Ok(schema) => move schema
    }
    let v = s.view()
    let .Some(info) = v.import_info() else { return ["missing info"] }
    let key = if v.definition("Key") is .Some(k) { if k.is_one_of() { "true" } else { "false" } } else { "-" }
    let repeatable = if v.directive("tag") is .Some(t) { if t.repeatable() { "true" } else { "false" } } else { "-" }
    let old = "-"
    if v.argument("Query","lookup","old") is .Some(arg) {
        old = if arg.deprecation_reason() is .Some(reason) { reason.to_owned() } else { "active" }
    }
    let assumptions = 0u64
    let extra = 0u64
    let changed = 0u64
    for i in 0..info.notice_count() {
        let .Some(n) = info.notice_at(i) else { return ["missing notice"] }
        if n.kind == .AssumedFalse { assumptions += 1 }
        if n.kind == .UnsupportedLocation { extra += 1 }
        if n.kind == .CatalogNormalization { changed += 1 }
    }
    ["valid", describe(v.field("Query","user")), describe(v.argument("Query","user","id")),
        describe(v.field("User","name")), describe(v.field("User","nickname")), describe(v.field("User","posts")),
        describe(v.argument("User","posts","first")), describe(v.field("Post","title")), move key, move repeatable,
        move old, describe(v.field("Query","nested")), "$assumptions", "$extra", "$changed",
        if info.deprecated_inclusion_verified() { "true" } else { "false" }]
}
`;

function nativeCase({ input, mode }, i) {
  assert(["Strict", "Compatible"].includes(mode) && typeof input === "string");
  return `
test "introspection_diff_${i}" {
    let line = std.json.encode(inspect_json(${quote(input)}, .${mode}))
    line.push("\\n")
    provide { std.sys.Host } { std.sys.Stdio.write_out(std.bytes.of_str(line))? }
}
`;
}

function compare(cases) {
  const dir = mkdtempSync(join(tmpdir(), "graphql-introspection-"));
  try {
    for (const file of readdirSync(".")) {
      if (file !== ".blood" && file.endsWith(".blood")) cpSync(file, join(dir, file));
    }
    mkdirSync(join(dir, "tests"));
    writeFileSync(join(dir, "tests/snapshot_tests.blood"), harness + cases.map(nativeCase).join(""));
    const run = spawnSync("blood", ["test", "--json", "--show-output", "-k", "introspection_diff_"], {
      cwd: dir, encoding: "utf8", maxBuffer: 20e6, env: { ...process.env, BLOOD_NO_VERDICT_CACHE: "1" },
    });
    if (run.status !== 0) throw Error((run.stderr || run.stdout || String(run.error)).slice(0, 2000));
    const results = new Map(JSON.parse(run.stdout).choices.map((c) => [c.name, c.observation]));
    assert.equal(results.size, cases.length);
    return cases.flatMap((sample, i) => {
      const row = results.get("graphql.introspection_diff_" + i);
      assert(row?.ran && row.stop === "Complete", row?.detail ?? "Missing uncached native result");
      const [status, ...cells] = JSON.parse(row.stdout.split("\n", 1)[0]);
      const failed = status === "error";
      assert(failed || status === "valid", status);
      assert.equal(cells.length, failed ? 1 : coordinates.length);
      const actual = failed ? { code: cells[0] } : Object.fromEntries(coordinates.map((name, j) => [name, cells[j]]));
      if (isDeepStrictEqual(actual, sample.expected)) {
        console.log(sample.id, sample.mode, sample.reason);
        return [];
      }
      const keys = new Set([...Object.keys(sample.expected), ...Object.keys(actual)]);
      const differences = [...keys].filter((key) => actual[key] !== sample.expected[key]);
      console.error(sample.id, differences.join(", "), JSON.stringify(actual));
      return [{ ...sample, actual, differences }];
    });
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

const blood = execFileSync("blood", ["-V"], { encoding: "utf8" }).trim();
const generator = hash(import.meta.filename);
let cases;
if (values.replay) {
  assert(!positionals.length && !values.inject, "Replay uses the saved input and expectation");
  const saved = JSON.parse(readFileSync(values.replay, "utf8"));
  assert.equal(saved.revision, revision, "Mismatched reference revision");
  assert.equal(saved.generator, generator, "Mismatched comparison driver");
  assert.equal(saved.node, process.version, "Mismatched Node version");
  assert.equal(saved.blood, blood, "Mismatched Blood version");
  cases = saved.failures;
  assert(cases.length > 0);
} else {
  assert.equal(positionals.length, 1, "Supply the pinned source directory or --replay FILE");
  cases = corpus(await reference(resolve(positionals[0])));
}
const failures = compare(cases);
console.log(`introspection cases=${cases.length} unexpected=${failures.length}`);
if (values.replay) {
  assert.deepEqual(failures, cases, "The recorded discrepancies did not reproduce");
  console.log("Reproduced every saved discrepancy");
} else if (failures.length) {
  if (!values.output) mkdirSync("build", { recursive: true });
  const evidence = { revision, node: process.version, blood, generator, injected: !!values.inject, failures };
  writeFileSync(output, JSON.stringify(evidence, null, 2) + "\n");
  process.exitCode = 1;
}
