"""CMuse stack VM."""
import sys


class VMError(Exception):
    pass


def truthy(v):
    return not (v is None or v is False or v == 0 or v == "")


def to_str(v):
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, float):
        return str(int(v)) if v == int(v) else repr(v)
    if isinstance(v, list):
        return "[" + ", ".join(to_str(x) for x in v) + "]"
    return str(v)


class Frame:
    __slots__ = ("code", "ip", "locals", "stack")

    def __init__(self, code, args):
        self.code = code
        self.ip = 0
        self.locals = list(args) + [None] * (len(code.locals) - len(args))
        self.stack = []


class VM:
    def __init__(self, functions, order, out=None):
        self.functions = functions
        self.order = order
        self.globals = {}
        self.out = out if out is not None else sys.stdout

    def run(self):
        main = self.functions["<main>"]
        return self.call(main, [])

    def call(self, code, args):
        frame = Frame(code, args)
        frames = [frame]
        while frames:
            fr = frames[-1]
            if fr.ip >= len(fr.code.code):
                frames.pop()
                if frames:
                    frames[-1].stack.append(None)
                else:
                    return None
                continue
            op, arg = fr.code.code[fr.ip]
            fr.ip += 1
            st = fr.stack
            if op == "CONST":
                st.append(fr.code.consts[arg])
            elif op == "LOAD":
                st.append(fr.locals[arg])
            elif op == "STORE":
                fr.locals[arg] = st.pop()
            elif op == "GLOAD":
                if arg not in self.globals:
                    raise VMError(f"undefined variable {arg}")
                st.append(self.globals[arg])
            elif op == "GSTORE":
                self.globals[arg] = st.pop()
            elif op == "POP":
                st.pop()
            elif op == "DUP":
                st.append(st[-1])
            elif op == "DUP2_INDEX":
                st.append(st[-2][st[-1]])
            elif op == "ADD":
                b, a = st.pop(), st.pop()
                st.append(self.add(a, b))
            elif op == "SUB":
                b, a = st.pop(), st.pop(); st.append(a - b)
            elif op == "MUL":
                b, a = st.pop(), st.pop(); st.append(a * b)
            elif op == "DIV":
                b, a = st.pop(), st.pop()
                if b == 0:
                    raise VMError("division by zero")
                if isinstance(a, int) and isinstance(b, int):
                    st.append(int(a / b))
                else:
                    st.append(a / b)
            elif op == "MOD":
                b, a = st.pop(), st.pop()
                if b == 0:
                    raise VMError("modulo by zero")
                st.append(a - int(a / b) * b)  # trunc-toward-zero, matches C backend
            elif op == "NEG":
                st.append(-st.pop())
            elif op == "NOT":
                st.append(not truthy(st.pop()))
            elif op == "EQ":
                b, a = st.pop(), st.pop(); st.append(a == b)
            elif op == "NE":
                b, a = st.pop(), st.pop(); st.append(a != b)
            elif op == "LT":
                b, a = st.pop(), st.pop(); st.append(a < b)
            elif op == "LE":
                b, a = st.pop(), st.pop(); st.append(a <= b)
            elif op == "GT":
                b, a = st.pop(), st.pop(); st.append(a > b)
            elif op == "GE":
                b, a = st.pop(), st.pop(); st.append(a >= b)
            elif op == "JUMP":
                fr.ip = arg
            elif op == "JUMP_IF_FALSE":
                if not truthy(st.pop()):
                    fr.ip = arg
            elif op == "JUMP_IF_FALSE_KEEP":
                if not truthy(st[-1]):
                    fr.ip = arg
            elif op == "JUMP_IF_TRUE_KEEP":
                if truthy(st[-1]):
                    fr.ip = arg
            elif op == "BUILD_ARRAY":
                elems = st[len(st) - arg:] if arg else []
                if arg:
                    del st[len(st) - arg:]
                st.append(list(elems))
            elif op == "INDEX":
                idx, obj = st.pop(), st.pop()
                st.append(obj[idx])
            elif op == "STORE_INDEX":
                val, idx, obj = st.pop(), st.pop(), st.pop()
                obj[idx] = val
                st.append(val)
            elif op == "CALL":
                fidx, argc = arg
                args = st[len(st) - argc:] if argc else []
                if argc:
                    del st[len(st) - argc:]
                callee = self.functions[self.order[fidx]]
                frames.append(Frame(callee, list(args)))
            elif op == "CALL_BUILTIN":
                name, argc = arg
                args = st[len(st) - argc:] if argc else []
                if argc:
                    del st[len(st) - argc:]
                st.append(self.builtin(name, list(args)))
            elif op == "RETURN":
                val = st.pop() if st else None
                frames.pop()
                if frames:
                    frames[-1].stack.append(val)
                else:
                    return val
            else:
                raise VMError(f"unknown opcode {op}")
        return None

    @staticmethod
    def add(a, b):
        if isinstance(a, str) or isinstance(b, str):
            return to_str(a) + to_str(b)
        if isinstance(a, list) and isinstance(b, list):
            return a + b
        return a + b

    def builtin(self, name, args):
        if name == "print":
            self.out.write("".join(to_str(a) for a in args))
            return None
        if name == "println":
            self.out.write(" ".join(to_str(a) for a in args) + "\n")
            return None
        if name == "len":
            return len(args[0])
        if name == "str":
            return to_str(args[0])
        if name == "int":
            v = args[0]
            return int(v) if not isinstance(v, bool) else (1 if v else 0)
        if name == "float":
            return float(args[0])
        if name == "push":
            args[0].append(args[1])
            return args[0]
        if name == "pop":
            return args[0].pop()
        if name == "exit":
            raise SystemExit(int(args[0]) if args else 0)
        raise VMError(f"unknown builtin {name}")
