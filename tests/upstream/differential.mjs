// Generate independent reference expectations in a disposable Blood package.
import {
  cpSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  readdirSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { createHash } from "node:crypto";
import { tmpdir } from "node:os";
import { resolve, join } from "node:path";
import { execFileSync, spawnSync } from "node:child_process";
import { comparePrinter } from "./print-differential.mjs";
const seed = Number(process.argv[3] ?? 1701);
const dir = mkdtempSync(join(tmpdir(), "graphql-diff-"));
const ref = resolve(process.argv[2]);
const revision = readFileSync("tests/upstream/REVISION", "utf8").trim();
const blood = execFileSync("blood", ["-V"], { encoding: "utf8" }).trim();
let state = seed >>> 0;
function pick(items) {
  state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
  return items[(state >>> 8) % items.length];
}
const cases = [];
function add(op, input) {
  const id = "diff_" + cases.length;
  cases.push({
    op,
    args: [op === "Lexer" ? { body: input } : input],
    id,
    title: id,
  });
}
for (let i = 0; i < 20; i++) {
  const name = pick(["a", "__typename", "Field_2", "query", "on"]);
  const val = pick([
    "-1.20e+3",
    "[true,null,{x: 42}]",
    '"😀"',
    '"""one\n  two"""',
    "ENUM",
  ]);
  const doc = pick([
    "query Q { " + name + "(x: " + val + ") }",
    "fragment F on T { " + name + " ... on T { x } }",
    "type T implements I { " + name + "(x: Int = " + val + "): [String!]! }",
    "input Filter { " + name + ": String = " + val + " }",
  ]);
  const prefix = pick(["", "# initial\r\n", ", ", "\uFEFF"]);
  for (const sample of [
    prefix + doc,
    prefix + doc.slice(0, -1),
    prefix + doc.replace("{", "{ :"),
  ]) {
    add("Lexer", sample);
    add("parse", sample);
  }
  add("parseValue", val);
  add("parseConstValue", "{ nested: [" + val + "] }");
  add("parseConstValue", "[{ nested: $x }]");
  add("parseValue", "[{ nested: $x }]");
  add("parse", "query Q { " + name + "(arg: [" + val + "]) { child } }");
  add("parseType", pick(["ID!!", "[ID!]!", "[T", "String"]));
}
for (const input of [
  "extend type T @tag { x: Missing } query Q { x }",
  "directive @d @tag repeatable on FIELD | OBJECT",
  "input I { a: Int = { nested: [$x] } }",
  "extend union U = | T | B",
  "extend type T",
  "type T { f:",
]) add("parse", input);
for (const input of [
  "T", "T.f", "T.f(a:)", "@d", "@d(a:)", "T ", "T..f", "T.f(a: )", "@d#x", "@d(a:)x",
]) add("parseSchemaCoordinate", input);
try {
  for (const f of readdirSync(".")
    .filter((f) => f !== ".blood" && f.endsWith(".blood"))
    .concat([
      "tests/tree_tests.blood",
      "tests/lex_assert_tests.blood",
      "tests/upstream/productions.txt",
    ])) {
    cpSync(f, join(dir, f));
  }
  writeFileSync(
    join(dir, "tests/upstream/inventory.jsonl"),
    cases.map((c) => JSON.stringify(c)).join("\n"),
  );
  execFileSync(
    process.execPath,
    [resolve("tests/upstream/generate.mjs"), ref],
    { cwd: dir },
  );
  if (process.argv.includes("--inject")) {
    const path = join(dir, "tests/parse_tests.blood");
    writeFileSync(
      path,
      readFileSync(path, "utf8").replace("Kind.Document", "Kind.Field"),
    );
  }
  const run = spawnSync("blood", ["test", "-k", "diff_"], {
    cwd: dir,
    encoding: "utf8",
    maxBuffer: 10e6,
    env: { ...process.env, BLOOD_NO_VERDICT_CACHE: "1" },
  });
  const injectPrinter = process.argv.includes("--inject-printer");
  const printer = await comparePrinter(dir, ref, injectPrinter);
  const output = run.stdout + run.stderr + printer.output;
  console.log(output);
  const badParser = run.status !== 0 || !run.stdout.includes("passed=" + cases.length + " ");
  if (badParser || printer.failures.length) {
    mkdirSync("build", { recursive: true });
    const failures = cases.filter((c) => output.includes("graphql." + c.id + " "));
    if (badParser && !failures.length) failures.push(...cases);
    failures.push(...printer.failures);
    writeFileSync(
      "build/differential.json",
      JSON.stringify(
        {
          seed,
          injected: process.argv.includes("--inject"),
          injectPrinter,
          options: { locations: true },
          generator: createHash("sha256").update(readFileSync(import.meta.filename)).digest("hex"),
          printerGenerator: createHash("sha256").update(readFileSync("tests/upstream/print-differential.mjs")).digest("hex"),
          parserRevision: execFileSync("git", ["rev-parse", "HEAD"], { encoding: "utf8" }).trim(),
          blood,
          revision,
          node: process.version,
          inputs: failures,
          output,
        },
        null,
        2,
      ),
    );
    process.exitCode = 1;
  }
} finally {
  rmSync(dir, { recursive: true, force: true });
}
