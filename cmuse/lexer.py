"""CMuse lexer: source text -> token stream."""
from dataclasses import dataclass

KEYWORDS = {
    "int", "float", "bool", "str", "void", "let",
    "if", "else", "while", "for", "return", "break", "continue",
    "true", "false",
}

TWO_CHAR = {"==", "!=", "<=", ">=", "&&", "||", "+=", "-=", "++", "--", "->"}
ONE_CHAR = set("+-*/%<>=!;,(){}[]:.")


@dataclass
class Token:
    kind: str      # INT, FLOAT, STR, IDENT, KW, OP, EOF
    value: object
    line: int
    col: int


class LexError(Exception):
    pass


def tokenize(src: str) -> list[Token]:
    toks: list[Token] = []
    i, line, col = 0, 1, 1
    n = len(src)

    def err(msg):
        raise LexError(f"{line}:{col}: {msg}")

    while i < n:
        c = src[i]
        if c in " \t\r":
            i += 1; col += 1; continue
        if c == "\n":
            i += 1; line += 1; col = 1; continue
        if src.startswith("//", i):
            while i < n and src[i] != "\n":
                i += 1
            continue
        if src.startswith("/*", i):
            end = src.find("*/", i + 2)
            if end < 0:
                err("unterminated block comment")
            seg = src[i:end + 2]
            line += seg.count("\n")
            col = len(seg.rsplit("\n", 1)[-1]) + 1
            i = end + 2
            continue
        if c == '"':
            j = i + 1
            buf = []
            while j < n and src[j] != '"':
                if src[j] == "\\" and j + 1 < n:
                    esc = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "0": "\0"}
                    buf.append(esc.get(src[j + 1], src[j + 1]))
                    j += 2
                elif src[j] == "\n":
                    err("unterminated string")
                else:
                    buf.append(src[j]); j += 1
            if j >= n:
                err("unterminated string")
            toks.append(Token("STR", "".join(buf), line, col))
            col += j - i + 1; i = j + 1
            continue
        if c.isdigit():
            j = i
            dot = False
            while j < n and (src[j].isdigit() or (src[j] == "." and not dot)):
                if src[j] == ".":
                    dot = True
                j += 1
            text = src[i:j]
            toks.append(Token("FLOAT" if dot else "INT",
                              float(text) if dot else int(text), line, col))
            col += j - i; i = j
            continue
        if c.isalpha() or c == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"):
                j += 1
            word = src[i:j]
            toks.append(Token("KW" if word in KEYWORDS else "IDENT", word, line, col))
            col += j - i; i = j
            continue
        two = src[i:i + 2]
        if two in TWO_CHAR:
            toks.append(Token("OP", two, line, col))
            i += 2; col += 2
            continue
        if c in ONE_CHAR:
            toks.append(Token("OP", c, line, col))
            i += 1; col += 1
            continue
        err(f"unexpected character {c!r}")
    toks.append(Token("EOF", None, line, col))
    return toks
