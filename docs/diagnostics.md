# Diagnosing a rejected input

On Err, Diagnostic.source contains the configured name and Diagnostic.message
describes the first problem. Branch on Diagnostic.kind instead of matching
English text. ErrorKind.Lexical covers invalid tokens, Syntax covers grammar
errors and Limit reports an exceeded [budget](api.md).

Position.offset is a zero-based UTF-8 byte offset. Line and column start at
one. Columns count Unicode scalars, including a single column for a tab.
CRLF advances one line. The public position(text, offset) helper scans the
prefix to compute a Position. Pass a valid byte boundary within the text.

For the incomplete input `{`, the missing selection is reported at end of
input, offset 1, line 1, column 2. Turning off node locations preserves
diagnostics. Use a request label as the source name and avoid logging raw
queries that may contain sensitive literals.
