"""CMuse command line: run / build / dis / check."""
import argparse
import io
import sys

from .parser import parse, ParseError
from .lexer import LexError
from .compiler import compile_program, disassemble, CompileError
from .vm import VM, VMError
from .cgen import generate_c


def load(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def main(argv=None):
    p = argparse.ArgumentParser(prog="cmuse", description="CMuse language toolchain")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("run", "dis", "check"):
        sp = sub.add_parser(name)
        sp.add_argument("file")
    bp = sub.add_parser("build")
    bp.add_argument("file")
    bp.add_argument("-o", "--output", default=None)
    args = p.parse_args(argv)

    try:
        src = load(args.file)
        program = parse(src)
        if args.cmd == "check":
            compile_program(program)
            print(f"{args.file}: ok")
            return 0
        if args.cmd == "dis":
            functions, order = compile_program(program)
            print(disassemble(functions, order))
            return 0
        if args.cmd == "build":
            c_src = generate_c(program)
            out = args.output or (args.file.rsplit(".", 1)[0] + ".c")
            with open(out, "w", encoding="utf-8") as f:
                f.write(c_src)
            print(f"wrote {out}")
            return 0
        # run
        functions, order = compile_program(program)
        VM(functions, order).run()
        return 0
    except (LexError, ParseError, CompileError, VMError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


def run_source(src: str) -> str:
    """Run CMuse source, return captured stdout (used by tests)."""
    program = parse(src)
    functions, order = compile_program(program)
    buf = io.StringIO()
    VM(functions, order, out=buf).run()
    return buf.getvalue()


if __name__ == "__main__":
    raise SystemExit(main())
