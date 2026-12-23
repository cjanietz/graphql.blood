export const bytes = (s) => Buffer.byteLength(s);
export function snapshot(node, text, role = "Root") {
  const loc = node.loc;
  const value = String(
    node.operation ??
      (typeof node.value === "object" ? "" : (node.value ?? "")),
  );
  const span = loc
    ? "@" +
      bytes(text.slice(0, loc.start)) +
      "-" +
      bytes(text.slice(0, loc.end))
    : "";
  let s =
    "Role." +
    role +
    ":Kind." +
    node.kind +
    (node.block ? "#" : "") +
    (node.repeatable ? "*" : "") +
    span +
    ":" +
    bytes(value) +
    ":" +
    value +
    "(";
  for (const [key, field] of Object.entries(node)) {
    if (key === "loc") continue;
    for (const child of Array.isArray(field) ? field : [field]) {
      if (child?.kind)
        s += snapshot(child, text, key[0].toUpperCase() + key.slice(1));
    }
  }
  return s + ")";
}
