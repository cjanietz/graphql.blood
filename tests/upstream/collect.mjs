// Run only against the verified, pinned checkout. Instrument test call sites,
// leaving GraphQL.js itself and every original assertion untouched.
import { readFileSync, writeFileSync, unlinkSync } from "node:fs";
import { resolve } from "node:path";
import { createHash } from "node:crypto";
const dir = resolve(process.argv[2]);
const files = readFileSync(new URL("SHA256SUMS", import.meta.url), "utf8")
  .trim()
  .split("\n");
const cases = [];
let suite = [],
  current,
  file,
  declaration = 0;
function describe(name, fn) {
  suite.push(name);
  fn();
  suite.pop();
}
function it(title, fn) {
  declaration++;
  current = { file, suite: suite.join("/"), title };
  const before = cases.length;
  fn();
  if (cases.length === before) capture("structural", []);
}
function capture(op, args) {
  const n =
    cases.length && cases.at(-1).declaration === declaration
      ? cases.at(-1).index + 1
      : 1;
  const id = "ref_" + String(declaration).padStart(3, "0") + "_" + n;
  const input = JSON.stringify(args, (key, value) =>
    key === "lexer" ? undefined : value,
  );
  cases.push({
    ...current,
    id,
    declaration,
    index: n,
    op,
    args: JSON.parse(input),
  });
}
function wrap(name, fn) {
  return function (...args) {
    capture(name, args);
    return new.target ? Reflect.construct(fn, args) : fn(...args);
  };
}
globalThis.corpus = { describe, it, wrap };
for (const line of files) {
  const [hash, path] = line.split(/ +/);
  const bytes = readFileSync(resolve(dir, path));
  if (createHash("sha256").update(bytes).digest("hex") !== hash)
    throw Error(path);
  if (!path.endsWith("-test.ts")) continue;
  file = path;
  const temp = resolve(dir, path + ".capture.ts");
  let code = bytes
    .toString()
    .replace(
      /import .* from 'node:test';/,
      "const {describe,it,wrap}=globalThis.corpus;",
    );
  const ops = [
    "parse",
    "parseValue",
    "parseType",
    "parseConstValue",
    "parseSchemaCoordinate",
    "getLocation",
    "getLocations",
    "dedentBlockStringLines",
    "printBlockString",
    "isPrintableAsBlockString",
    "isPunctuatorTokenKind",
  ];
  if (file.endsWith("/source-test.ts")) ops.push("Source");
  if (file.endsWith("/lexer-test.ts")) ops.push("Lexer");
  if (file.endsWith("/schemaCoordinateLexer-test.ts"))
    ops.push("SchemaCoordinateLexer");
  if (file.endsWith("/parser-test.ts")) ops.push("Parser");
  for (const name of ops)
    code = code.replaceAll(
      new RegExp("(?<![.\\w])" + name + "\\(", "g"),
      "(wrap('" + name + "'," + name + "))(",
    );
  writeFileSync(temp, code, { flag: "wx" });
  try {
    await import(temp);
  } finally {
    unlinkSync(temp);
  }
}
console.log(JSON.stringify(cases));
