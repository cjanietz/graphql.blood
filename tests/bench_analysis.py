"""Measure operation planning on already validated indexed and detached inputs."""
import sys

from bench_validation import DIAMONDS, IDS, PROFILE, SCHEMA, quote, run_benchmarks

PETS = [("pets.graphqls", "type Query { pet: Pet } union Pet = Cat | Dog "
         "type Cat { meow: String } type Dog { bark: String }")]
CHAIN = "query Deep { ...F0 } " + "".join(
    f"fragment F{i} on Query {{ ...F{i+1} }} " for i in range(999)) + "fragment F999 on Query { id }"
FIXTURES = {
    "profile": (SCHEMA, PROFILE, "user", 0),
    "union": (PETS, "query Read($show: Boolean!) { pet { kind: __typename "
              "... on Cat { sound: meow } ... on Dog { sound: bark @include(if: $show) } } }", "pet", 0),
    "aliases": (IDS, "{ " + "k:id " * 64 + "}", "k", 0),
    "diamonds": (IDS, DIAMONDS, "id", 257),
    "chain": (IDS, CHAIN, "id", 1000),
}

HARNESS = r"""
namespace graphql.analyze

// Check borrowed reads on a finished plan, outside the planning samples.
priv fn inspect_views(doc: graphql.validate.ValidatedDocument, p: OperationPlan) needs { std.test.Asserts } {
    let allocs = std.perf.heap_allocs()
    let bytes = std.perf.heap_bytes()
    assert operation_at(doc, 0) is .Some(h) && h.name() == p.header().name()
    assert operation_at(doc, doc.operation_count()).is_none()
    let fragments = p.dependencies().fragments()
    for i in 0..fragments.len() {
        assert fragments.at(i) is .Some(f) && f.syntax().kind == .FragmentDefinition
    }
    assert fragments.at(fragments.len()).is_none()
    let vars = p.variables()
    for i in 0..vars.len() {
        assert vars.at(i) is .Some(v) && v.definition().syntax().kind == .VariableDefinition
    }
    assert vars.at(vars.len()).is_none()
    let .Some(root) = p.result().at(0) else { assert false
        return }
    for i in 0..root.occurrence_count() {
        assert root.occurrence_at(i) is .Some(o) && o.site().syntax().kind == .Field
            && o.parent().is_some() && o.declaration().is_some()
    }
    assert std.perf.heap_allocs() == allocs && std.perf.heap_bytes() == bytes
}

priv fn inspect(p: OperationPlan, key: str, edges: u64) needs { std.test.Asserts } {
    assert p.dependencies().spreads().len() == edges
    let .Some(q) = p.result().branch("Query") else { assert false
        return }
    let .Some(f) = q.field(key) else { assert false
        return }
    assert q.len() == 1 && f.presence() is .Always
    if key == "user" {
        assert f.children() is .Some(s) && s.branch("User") is .Some(u) && u.len() == 3
            && u.field("label") is .Some(n) && n.name() == "nickname" && p.variables().len() == 2
    } else if key == "pet" {
        assert f.children() is .Some(s) && s.len() == 2 && s.discriminator_count() == 1
            && s.branch("Dog") is .Some(d) && d.field("sound") is .Some(sound) && sound.presence() is .Conditional(_)
    } else if key == "k" { assert f.occurrence_count() == 64 }
    else { assert p.dependencies().fragments().len() == (if edges == 257 { 193u64 } else { 1000u64 }) }
}

priv fn sample(v: view graphql.validate.ValidatedDocument, key: str, edges: u64, form: str,
               timed: bool, mut rows: str) needs { std.test.Asserts } {
    let count = if timed { 110u64 } else { 1u64 }
    let opts = Options { max_work: 10000, max_records: 10000, max_spreads: edges }
    for i in 0..count {
        let allocs = std.perf.heap_allocs()
        let bytes = std.perf.heap_bytes()
        let start = std.perf.now_ns()
        let result = operation(v, .Sole, opts)
        let elapsed = std.perf.now_ns() - start
        let used = std.perf.heap_allocs() - allocs
        let volume = std.perf.heap_bytes() - bytes
        let .Ok(p) = move result else { assert false
            return }
        inspect(p, key, edges)
        if !timed { inspect_views(v, p) }
        if i >= 10 { rows.push("$form $elapsed $used $volume\n") }
    }
}

priv fn fixture(sdl: Vec<graphql.SourceInput>, query: str, key: str, edges: u64, timed: bool)
    -> str needs { std.test.Asserts } {
    let .Ok(files) = graphql.load_sources(sdl, graphql.Options {}, 1) else { assert false
        return "" }
    let .Ok(schema) = graphql.schema.compile(move files, graphql.schema.CompileOptions {}) else { assert false
        return "" }
    let source = graphql.SourceInput { name: "query.graphql", text: query.clone() }
    let .Ok(ops) = graphql.load_sources([move source], graphql.Options {}, 1) else { assert false
        return "" }
    let .Ok(index) = graphql.index_documents(move ops, 1000, 1) else { assert false
        return "" }
    let .Ok(tree) = graphql.parse_with(query, graphql.Options { locations: false }) else { assert false
        return "" }
    let .Ok(a) = graphql.validate.document(schema.view(), .Indexed(index), graphql.validate.Options {}) else {
        assert false
        return ""
    }
    let .Ok(b) = graphql.validate.document(schema.view(), .Detached(tree.root), graphql.validate.Options {}) else {
        assert false
        return ""
    }
    let rows = ""
    sample(a, key, edges, "indexed", timed, mut rows)
    sample(b, key, edges, "detached", timed, mut rows)
    move rows
}
"""


def generate(name, schema, query, key, edges):
    files = ", ".join(f"graphql.SourceInput {{ name: {quote(path)}, text: {quote(text)} }}"
                      for path, text in schema)
    inputs = f"[{files}], {quote(query)}"
    expected = "wrong" if "--inject" in sys.argv and name == "profile" else key
    return f"""
test "preflight {name}" {{
    let rows = fixture({inputs}, {quote(expected)}, {edges}, false)
    assert rows.is_empty()
}}

test "measure {name}" {{
    let rows = fixture({inputs}, {quote(key)}, {edges}, true)
    provide {{ std.sys.Host }} {{ std.sys.Stdio.write_out(std.bytes.of_str(rows))? }}
}}
"""


if __name__ == "__main__":
    code = HARNESS + "".join(generate(name, *values) for name, values in FIXTURES.items())
    run_benchmarks(code, len(FIXTURES))
