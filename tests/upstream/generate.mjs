// Translate GraphQL.js cases to native Blood assertions. See LICENSE.
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { witnesses } from "./grammar.mjs";
const root = resolve(process.argv[2] + "/src/language");
const { Lexer, isPunctuatorTokenKind } = await import(root + "/lexer.ts");
const { SchemaCoordinateLexer } = await import(
  root + "/schemaCoordinateLexer.ts"
);
const { Source } = await import(root + "/source.ts");
import { snapshot } from "./normalize.mjs";
const parser = await import(root + "/parser.ts");
const cases = readFileSync("tests/upstream/inventory.jsonl", "utf8")
  .trim()
  .split("\n")
  .map(JSON.parse);
const rows = [];
const out = new Map();
const quote = (s) =>
  '"' +
  [...s]
    .map((c) =>
      c === "$"
        ? "$$"
        : c.charCodeAt(0) < 32
          ? "\\x" + c.charCodeAt(0).toString(16).padStart(2, "0")
          : JSON.stringify(c).slice(1, -1),
    )
    .join("") +
  '"';
const bytes = (s) => Buffer.byteLength(s);
function locate(text, index) {
  const prefix = text.slice(0, index);
  const lines = prefix.split(/\r\n?|\n/);
  return [bytes(prefix), lines.length, 1 + [...lines.at(-1)].length];
}
for (const { op, args, id, title, declaration } of cases) {
  let group,
    code = "",
    reason;
  const [a, b] = args;
  if (["isPrintableAsBlockString", "printBlockString"].includes(op))
    reason = "Block string printing is outside parsing";
  if (op === "Source")
    reason =
      "JS Source branding or optional locationOffset constructor outside the source-relative API";
  if (op === "getLocation" || op === "getLocations") {
    group = "location";
    const items = op === "getLocation" ? [{ source: a, start: b }] : a;
    if (!items.length) reason = "JS batch helper has no positions to translate";
    for (const {
      source: { body },
      start,
    } of items) {
      if (!body.slice(0, start).isWellFormed()) {
        reason =
          "UTF-16 position inside a surrogate pair has no scalar boundary";
        break;
      }
      const [offset, line, column] = locate(body, start);
      code +=
        "    assert position(" +
        quote(body) +
        ", " +
        offset +
        ") == Position { offset: " +
        offset +
        ", line: " +
        line +
        ", column: " +
        column +
        " }\n";
    }
  }
  if (op === "Lexer" || op === "SchemaCoordinateLexer") {
    const text = a.body;
    const coord = op === "SchemaCoordinateLexer";
    if (!text.isWellFormed())
      reason =
        "Raw lone UTF-16 surrogate cannot be represented in a UTF-8 Blood str";
    else if ([4, 186].includes(declaration))
      reason = "JavaScript object branding";
    else {
      group = "lexer";
      const lexer = new (coord ? SchemaCoordinateLexer : Lexer)(
        new Source(text),
      );
      code =
        "    let p = Cursor { text: " +
        quote(text) +
        ", options: Options { source: " +
        quote(a.name ?? "GraphQL request") +
        " }, coordinate: " +
        coord +
        " }\n";
      try {
        for (;;) {
          const t = lexer.advance();
          const val = t.value ?? (t.kind === "<EOF>" ? "" : t.kind);
          code +=
            "    check_token(mut p, " +
            [
              quote(t.kind),
              quote(val),
              bytes(text.slice(0, t.start)),
              bytes(text.slice(0, t.end)),
            ].join(", ") +
            ")\n";
          if (t.kind === "<EOF>") break;
        }
      } catch (e) {
        const [offset, line, column] = locate(text, e.positions[0]);
        code +=
          "    p.advance()\n    check_error(p, " +
          offset +
          ")\n    let .Some(err) = p.problem else { assert false\n        return }\n    assert err.kind == .Lexical\n    assert err.position.line == " +
          line +
          "\n    assert err.position.column == " +
          column +
          "\n    assert err.source == " +
          quote(a.name ?? "GraphQL request") +
          "\n";
      }
    }
  }
  if (op === "isPunctuatorTokenKind") {
    group = "lexer";
    code =
      "    assert punctuation(" +
      quote(a) +
      ") == " +
      isPunctuatorTokenKind(a) +
      "\n";
  }
  if (op === "dedentBlockStringLines") {
    group = "strings";
    const { dedentBlockStringLines } = await import(root + "/blockString.ts");
    code =
      "    assert dedent(" +
      quote(a.join("\n")) +
      ") == " +
      quote(dedentBlockStringLines(a).join("\n")) +
      "\n";
  }
  if (op === "structural") {
    group = "kind";
    code =
      '    let name: Kind = .Name\n    assert name != Kind.Argument\n    assert std.text.show(name) == "Kind.Name"\n';
  }
  if (b?.experimentalFragmentArguments)
    reason = "Experimental fragment arguments";
  if (b?.allowEmptySelectionSets === false)
    reason = "Nonstandard opt-out of stable empty selection sets";
  if ([26, 36].includes(declaration))
    reason = "Custom JS lexer injection and token links";
  if (
    !reason &&
    ([
      "parseValue",
      "parseConstValue",
      "parseType",
      "parseSchemaCoordinate",
    ].includes(op) ||
      ["Parser", "parse"].includes(op))
  ) {
    const method = op === "Parser" ? "parse" : op;
    group = op;
    const text = a.body ?? a;
    const fn = {
      Parser: "parse",
      parse: "parse",
      parseValue: "parse_value",
      parseConstValue: "parse_const_value",
      parseType: "parse_type",
      parseSchemaCoordinate: "parse_schema_coordinate",
    }[op];
    const opts = [];
    if (b?.maxSourceLength != null)
      opts.push("max_bytes: " + bytes(text.slice(0, b.maxSourceLength)));
    if (b?.maxLexicalTokens != null || b?.maxTokens != null)
      opts.push("max_tokens: " + (b.maxLexicalTokens ?? b.maxTokens));
    if (b?.maxComments != null) opts.push("max_comments: " + b.maxComments);
    if (b?.noLocation) opts.push("locations: false");
    if (a.name) opts.push("source: " + quote(a.name));
    const call = opts.length
      ? fn +
        "_with(" +
        quote(text) +
        ", Options { " +
        opts.join(", ") +
        " }" +
        (op === "parseValue" ? ", false" : "") +
        ")"
      : fn + "(" + quote(text) + ")";
    try {
      const tree = parser[method](text, b ?? {});
      code =
        "    check_tree(" + call + ", " + quote(snapshot(tree, text)) + ")\n";
      if (declaration === 37)
        code +=
          "    let .Ok(t) = " +
          call +
          " else { assert false\n        return }\n    assert t.token_count == " +
          tree.tokenCount +
          "\n";
      if (declaration === 64)
        code +=
          "    let .Ok(t) = " +
          call +
          " else { assert false\n        return }\n    assert t.source == " +
          quote(text) +
          "\n";
    } catch (e) {
      if (!e.positions) throw e;
      const [offset, line, column] = locate(text, e.positions[0]);
      const kind = e.message.includes("aborted")
        ? "Limit"
        : e.message.includes("Invalid character")
          ? "Lexical"
          : "Syntax";
      const expected = e.message.match(/Expected ("[^"]+"|Name|<EOF>),/);
      const hint = expected
        ? expected[1]
            .replaceAll('"', "")
            .replace("Name", "name")
            .replace("<EOF>", "end of input")
        : e.message.includes("constant value")
          ? "constant value"
          : e.message.includes("reserved")
            ? "enum name"
            : e.message.includes("Unexpected description")
              ? "Description"
              : kind === "Limit"
                ? "limit"
                : kind === "Lexical"
                  ? "character"
                  : "Expected";
      code =
        "    check_failure(" +
        call +
        ", Position { offset: " +
        offset +
        ", line: " +
        line +
        ", column: " +
        column +
        " }, ." +
        kind +
        ", " +
        quote(a.name ?? "GraphQL request") +
        ", " +
        quote(hint) +
        ")\n";
    }
  }
  if (reason) rows.push({ id, status: "excluded", reason });
  else if (code) {
    rows.push({ id, status: "ported", tests: ["graphql." + id] });
    out.set(
      group,
      (out.get(group) ??
        "namespace graphql\n\n// Generated from GraphQL.js. See upstream/LICENSE.\n") +
        "\n// " +
        title +
        '\ntest "' +
        id +
        '" {\n' +
        code +
        "}\n",
    );
  } else rows.push({ id, status: "pending" });
}
for (const [group, source] of out)
  writeFileSync("tests/" + group + "_tests.blood", source);
for (const id of readFileSync("tests/upstream/productions.txt", "utf8")
  .trim()
  .split("\n"))
  rows.push({ id, status: "ported", tests: witnesses.get(id) });
writeFileSync(
  "tests/upstream/manifest.json",
  "[\n" + rows.map((x) => JSON.stringify(x)).join(",\n") + "\n]\n",
);
