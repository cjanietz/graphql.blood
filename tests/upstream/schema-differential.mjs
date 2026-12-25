// Compare compiled schemas in a disposable package, independent of the parser inventory.
import { execFileSync, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { isDeepStrictEqual } from "node:util";
import { quote } from "./normalize.mjs";

const ref = resolve(process.argv[2]);
const injected = process.argv.includes("--inject");
const revision = readFileSync("tests/upstream/REVISION", "utf8").trim();
const hash = (file) => createHash("sha256").update(readFileSync(file)).digest("hex");
for (const line of readFileSync("tests/upstream/SCHEMA_SHA256SUMS", "utf8").trim().split("\n")) {
  const [expected, file] = line.split("  ");
  if (hash(join(ref, file)) !== expected) throw Error(`Expected ${file} from ${revision}`);
}
const gql = await import(pathToFileURL(join(ref, "src/index.ts")));
const { validateSDL } = await import(pathToFileURL(join(ref, "src/validation/validate.ts")));

const root = { name: "root.graphqls", text: "type Query { user(id: ID!): User }\ntype User { name: String! }" };
const extension = "extend type User { nickname: String posts(first: Int!): [Post!]! }";
const posts = { name: "posts.graphqls", text: extension + "\ntype Post { title: String! }" };
const signature = {
  query: "Query", "Query.user": "User", "Query.user(id:)": "ID! required",
  "User.name": "String!", "User.nickname": "String", "User.posts": "[Post!]!",
  "User.posts(first:)": "Int! required", "Post.title": "String!",
};
const cases = [];
function add(id, files, code, difference) {
  const success = id.startsWith("profile_") ? { valid: true, signature } : { valid: true };
  const expected = {
    reference: code && !difference ? { valid: false } : success,
    compiler: code ? { valid: false, code } : success,
  };
  cases.push({ id, files, expected, difference });
}
for (const reversed of [false, true]) {
  const order = (file) => reversed ? [file, root] : [root, file];
  const suffix = reversed ? "extension_first" : "root_first";
  add("profile_" + suffix, order(posts));
  add("missing_" + suffix, order({ ...posts, text: extension }), "UNKNOWN_TYPE");
}
function sample(id, sdl, code, difference) {
  add(id, [{ name: id + ".graphqls", text: "type Query { id: ID }\n" + sdl }], code, difference);
}
sample("finite_list", "input A { next: [A!]! }");
sample("finite_choice", "input A @oneOf { next: A id: ID }");
sample("explicit_null", "input A { next: A = {next: null} }");
sample("recursive_input", "input A { next: A! }", "INPUT_CYCLE");
sample("recursive_choice", "input A @oneOf { next: A }", "INPUT_CYCLE");
sample("recursive_default", "input A { next: A = {} }", "DEFAULT_CYCLE");
sample("required_choice", "input A @oneOf { id: ID! }", "INVALID_ONE_OF");
sample("deprecated_implementation", "interface A { id: ID } type B implements A { id: ID @deprecated }", "INVALID_INTERFACE");
sample("covariant", "interface N { id: ID } type P implements N { id: ID! } " +
  "interface F { items(n: Int): [N] } type B implements F { items(n: Int, limit: Int! = 10): [P!]! }");
sample("extension_one_of", "input A { id: ID } extend input A @oneOf", "INVALID_ONE_OF",
  "Input object extensions cannot introduce OneOf status.");
sample("directive_self", "directive @d @d on DIRECTIVE_DEFINITION", "DIRECTIVE_CYCLE",
  "A directive definition cannot reference itself.");
sample("directive_input", "directive @d(arg: A) on INPUT_FIELD_DEFINITION input A { id: ID @d }",
  "DIRECTIVE_CYCLE", "A directive cannot refer to itself through an argument type.");
sample("builtin_scalar", "scalar String", "BUILTIN_CONFLICT", "The compiler reserves standard scalar names.");
sample("builtin_object", "type Int { id: ID }", "BUILTIN_CONFLICT", "A standard scalar cannot be an object.");
sample("mixed", "query Read { id }", "EXPECTED_SDL", "The compiler requires an SDL-only source set.");
sample("strict_scalar", 'scalar Date type Time { at(date: Date = "today"): Date }',
  "INVALID_CUSTOM_SCALAR", "The strict compiler requires a checker for non-null custom literals.");

function reference({ files, expected }) {
  const definitions = files.flatMap(({ name, text }) => gql.parse(new gql.Source(text, name)).definitions);
  const document = { kind: gql.Kind.DOCUMENT, definitions };
  let schema;
  try {
    schema = gql.buildASTSchema(document);
  } catch (error) {
    if (validateSDL(document).length) return { valid: false };
    throw error;
  }
  if (gql.validateSchema(schema).length) return { valid: false };
  if (!expected.reference.signature) return { valid: true };
  const field = (type, key) => schema.getType(type).getFields()[key];
  const arg = (f, name) => {
    const a = f.args.find((x) => x.name === name);
    return String(a.type) + (gql.isRequiredArgument(a) ? " required" : "");
  };
  return { valid: true, signature: {
    query: schema.getQueryType().name,
    "Query.user": String(field("Query", "user").type),
    "Query.user(id:)": arg(field("Query", "user"), "id"),
    "User.name": String(field("User", "name").type),
    "User.nickname": String(field("User", "nickname").type),
    "User.posts": String(field("User", "posts").type),
    "User.posts(first:)": arg(field("User", "posts"), "first"),
    "Post.title": String(field("Post", "title").type),
  } };
}

const harness = `namespace graphql

priv fn describe(found: Option<graphql.schema.Declaration>) -> str {
    let .Some(d) = found else { return "missing" }
    let .Some(t) = d.type_ref() else { return "untyped" }
    let text = t.text()
    if d.required() == .Some(true) { text.push(" required") }
    move text
}

priv fn inspect(files: Vec<SourceInput>, profile: bool) -> Vec<str> {
    let .Ok(sources) = load_sources(files, Options {}, 1) else { return ["parse error"] }
    match move graphql.schema.compile(move sources, graphql.schema.CompileOptions {}) {
        .Err(r) => return ["invalid", r.issues()[0].code.clone()],
        .Ok(s) => {
            if !profile { return ["valid"] }
            let v = s.view()
            let .Some(q) = v.root("query") else { return ["missing query"] }
            return ["valid", q.name().to_owned(), describe(v.field("Query","user")),
                describe(v.argument("Query","user","id")), describe(v.field("User","name")),
                describe(v.field("User","nickname")), describe(v.field("User","posts")),
                describe(v.argument("User","posts","first")), describe(v.field("Post","title"))]
        }
    }
}
`;
function nativeCase({ id, files, expected }) {
  const sources = files.map(({ name, text }) =>
    `SourceInput { name: ${quote(name)}, text: ${quote(text)} }`);
  return `
test "schema_diff_${id}" {
    let rows = inspect([${sources.join(", ")}], ${!!expected.compiler.signature})
    let line = std.json.encode(rows)
    line.push("\\n")
    provide { std.sys.Host } { std.sys.Stdio.write_out(std.bytes.of_str(line))? }
}
`;
}

function compiler(result) {
  if (!result?.ran || result.stop !== "Complete") throw Error(result?.detail || "Missing native result");
  const [status, ...rows] = JSON.parse(result.stdout.split("\n", 1)[0]);
  if (status === "invalid" && rows.length === 1) return { valid: false, code: rows[0] };
  if (status !== "valid") throw Error(status);
  if (!rows.length) return { valid: true };
  const keys = Object.keys(signature);
  if (rows.length !== keys.length) throw Error("Incomplete native signature");
  return { valid: true, signature: Object.fromEntries(keys.map((key, i) => [key, rows[i]])) };
}

const dir = mkdtempSync(join(tmpdir(), "graphql-schema-diff-"));
try {
  for (const file of readdirSync(".")) {
    if (file !== ".blood" && file.endsWith(".blood")) cpSync(file, join(dir, file));
  }
  mkdirSync(join(dir, "tests"));
  writeFileSync(join(dir, "tests/schema_diff_tests.blood"), harness + cases.map(nativeCase).join(""));
  const run = spawnSync("blood", ["test", "--json", "--show-output", "-k", "schema_diff_"], {
    cwd: dir, encoding: "utf8", maxBuffer: 10e6, env: { ...process.env, BLOOD_NO_VERDICT_CACHE: "1" },
  });
  const results = new Map();
  try {
    for (const c of JSON.parse(run.stdout).choices) results.set(c.name, c.observation);
  } catch {
    console.error(run.stderr || run.stdout);
  }
  const failures = [];
  for (const sample of cases) {
    const actual = {};
    try {
      actual.reference = reference(sample);
      actual.compiler = compiler(results.get("graphql.schema_diff_" + sample.id));
      if (injected && sample.id === "profile_root_first" && actual.compiler.signature) {
        actual.compiler.signature["User.posts"] = "[Post]";
      }
    } catch (error) {
      actual.error = error.message;
    }
    if (!isDeepStrictEqual(actual, sample.expected)) {
      failures.push({ ...sample, actual });
      console.error(sample.id, JSON.stringify(actual));
    } else if (sample.difference) {
      console.log(`${sample.id}: reference accepts, compiler rejects. ${sample.difference}`);
    }
  }
  const differences = cases.filter((sample) => sample.difference).length;
  console.log(`schema cases=${cases.length} expected-differences=${differences} unexpected=${failures.length}`);
  if (failures.length || run.status !== 0 || results.size !== cases.length) {
    const command = (cmd, ...args) => execFileSync(cmd, args, { encoding: "utf8" }).trim();
    const record = {
      revision, injected, node: process.version, blood: command("blood", "-V"),
      base: command("git", "rev-parse", "HEAD"), generator: hash(import.meta.filename),
      options: { scalarPolicy: "Strict", maxIssues: 1 }, failures,
    };
    if (run.status !== 0 || results.size !== cases.length) {
      record.native = { status: run.status, count: results.size, output: run.stderr || run.stdout };
    }
    mkdirSync("build", { recursive: true });
    writeFileSync("build/schema-differential.json", JSON.stringify(record, null, 2) + "\n");
    process.exitCode = 1;
  }
} finally {
  rmSync(dir, { recursive: true, force: true });
}
