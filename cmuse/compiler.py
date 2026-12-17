"""CMuse bytecode compiler: AST -> stack-machine bytecode."""
from . import ast_nodes as A

BUILTINS = {"print", "println", "len", "str", "int", "float", "push", "pop", "exit"}


class CompileError(Exception):
    pass


class Code:
    def __init__(self, name, nparams=0):
        self.name = name
        self.nparams = nparams
        self.consts = []
        self.code = []          # list of [op, arg]
        self.locals = []        # slot -> name
        self.scopes = [{}]      # name -> slot

    def const(self, v):
        self.consts.append(v)
        return len(self.consts) - 1

    def emit(self, op, arg=None):
        self.code.append([op, arg])
        return len(self.code) - 1

    def declare(self, name):
        slot = len(self.locals)
        self.locals.append(name)
        self.scopes[-1][name] = slot
        return slot

    def resolve(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def push_scope(self):
        self.scopes.append({})

    def pop_scope(self):
        self.scopes.pop()


class Compiler:
    def __init__(self, program: A.Program):
        self.program = program
        self.functions = {}     # name -> Code
        self.func_order = []
        self.loops = []         # (break_jumps, continue_addr or jumps)

    def compile(self):
        for item in self.program.items:
            if isinstance(item, A.FuncDef):
                if item.name in self.functions:
                    raise CompileError(f"duplicate function {item.name}")
                code = Code(item.name, len(item.params))
                self.functions[item.name] = code
                self.func_order.append(item.name)
        for item in self.program.items:
            if isinstance(item, A.FuncDef):
                self.compile_func(item)
        main = Code("<main>")
        self.functions["<main>"] = main
        has_stmts = False
        for item in self.program.items:
            if not isinstance(item, A.FuncDef):
                has_stmts = True
                self.compile_stmt(main, item)
        if not has_stmts and "main" in self.functions:
            main.emit("CALL", (self.func_order.index("main"), 0))
            main.emit("POP")
        main.emit("CONST", main.const(None))
        main.emit("RETURN")
        return self.functions, self.func_order

    def compile_func(self, fn: A.FuncDef):
        code = self.functions[fn.name]
        for _t, pname in fn.params:
            code.declare(pname)
        for stmt in fn.body:
            self.compile_stmt(code, stmt)
        code.emit("CONST", code.const(None))
        code.emit("RETURN")

    # ---------- statements ----------
    def compile_block(self, code, stmts):
        code.push_scope()
        for s in stmts:
            self.compile_stmt(code, s)
        code.pop_scope()

    def compile_stmt(self, code, s):
        if isinstance(s, A.Block):
            self.compile_block(code, s.stmts)
        elif isinstance(s, A.VarDecl):
            if s.init is not None:
                self.compile_expr(code, s.init)
            else:
                code.emit("CONST", code.const(None))
            slot = code.declare(s.name)
            code.emit("STORE", slot)
        elif isinstance(s, A.ExprStmt):
            self.compile_expr(code, s.expr)
            code.emit("POP")
        elif isinstance(s, A.If):
            self.compile_expr(code, s.cond)
            jf = code.emit("JUMP_IF_FALSE", None)
            self.compile_block(code, s.then)
            if s.otherwise:
                j = code.emit("JUMP", None)
                code.code[jf][1] = len(code.code)
                self.compile_block(code, s.otherwise)
                code.code[j][1] = len(code.code)
            else:
                code.code[jf][1] = len(code.code)
        elif isinstance(s, A.While):
            start = len(code.code)
            self.compile_expr(code, s.cond)
            jf = code.emit("JUMP_IF_FALSE", None)
            self.loops.append(([], start))
            self.compile_block(code, s.body)
            breaks, _ = self.loops.pop()
            code.emit("JUMP", start)
            end = len(code.code)
            code.code[jf][1] = end
            for b in breaks:
                code.code[b][1] = end
        elif isinstance(s, A.For):
            code.push_scope()
            if s.init is not None:
                self.compile_stmt(code, s.init)
            start = len(code.code)
            jf = None
            if s.cond is not None:
                self.compile_expr(code, s.cond)
                jf = code.emit("JUMP_IF_FALSE", None)
            self.loops.append(([], None))
            self.compile_block(code, s.body)
            breaks, _ = self.loops.pop()
            step_addr = len(code.code)
            if s.step is not None:
                self.compile_expr(code, s.step)
                code.emit("POP")
            code.emit("JUMP", start)
            end = len(code.code)
            if jf is not None:
                code.code[jf][1] = end
            for b in breaks:
                code.code[b][1] = end
            # patch continues to step
            for i, (op, arg) in enumerate(code.code):
                if op == "CONTINUE_PATCH":
                    code.code[i] = ["JUMP", step_addr]
            code.pop_scope()
        elif isinstance(s, A.Return):
            if s.value is not None:
                self.compile_expr(code, s.value)
            else:
                code.emit("CONST", code.const(None))
            code.emit("RETURN")
        elif isinstance(s, A.Break):
            if not self.loops:
                raise CompileError("break outside loop")
            j = code.emit("JUMP", None)
            self.loops[-1][0].append(j)
        elif isinstance(s, A.Continue):
            if not self.loops:
                raise CompileError("continue outside loop")
            _breaks, cont = self.loops[-1]
            if cont is None:
                code.emit("CONTINUE_PATCH")
            else:
                code.emit("JUMP", cont)
        else:
            raise CompileError(f"unknown statement {s!r}")

    # ---------- expressions ----------
    def compile_expr(self, code, e):
        if isinstance(e, A.Literal):
            code.emit("CONST", code.const(e.value))
        elif isinstance(e, A.Name):
            slot = code.resolve(e.name)
            if slot is not None:
                code.emit("LOAD", slot)
            else:
                code.emit("GLOAD", e.name)
        elif isinstance(e, A.ArrayLit):
            for el in e.elems:
                self.compile_expr(code, el)
            code.emit("BUILD_ARRAY", len(e.elems))
        elif isinstance(e, A.Index):
            self.compile_expr(code, e.obj)
            self.compile_expr(code, e.index)
            code.emit("INDEX")
        elif isinstance(e, A.Unary):
            self.compile_expr(code, e.operand)
            code.emit("NEG" if e.op == "-" else "NOT")
        elif isinstance(e, A.Binary):
            self.compile_binary(code, e)
        elif isinstance(e, A.Assign):
            self.compile_assign(code, e)
        elif isinstance(e, A.Call):
            for a in e.args:
                self.compile_expr(code, a)
            if e.callee in BUILTINS and e.callee not in self.functions:
                code.emit("CALL_BUILTIN", (e.callee, len(e.args)))
            elif e.callee in self.functions:
                want = self.functions[e.callee].nparams
                if want != len(e.args):
                    raise CompileError(
                        f"{e.callee} expects {want} args, got {len(e.args)}")
                code.emit("CALL", (self.func_order.index(e.callee), len(e.args)))
            else:
                raise CompileError(f"unknown function {e.callee}")
        else:
            raise CompileError(f"unknown expression {e!r}")

    def compile_binary(self, code, e):
        if e.op == "&&":
            self.compile_expr(code, e.left)
            jf = code.emit("JUMP_IF_FALSE_KEEP", None)
            code.emit("POP")
            self.compile_expr(code, e.right)
            code.code[jf][1] = len(code.code)
            return
        if e.op == "||":
            self.compile_expr(code, e.left)
            jt = code.emit("JUMP_IF_TRUE_KEEP", None)
            code.emit("POP")
            self.compile_expr(code, e.right)
            code.code[jt][1] = len(code.code)
            return
        self.compile_expr(code, e.left)
        self.compile_expr(code, e.right)
        ops = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV", "%": "MOD",
               "==": "EQ", "!=": "NE", "<": "LT", "<=": "LE", ">": "GT", ">=": "GE"}
        code.emit(ops[e.op])

    def compile_assign(self, code, e):
        if isinstance(e.target, A.Name):
            if e.op == "=":
                self.compile_expr(code, e.value)
            else:
                self.compile_expr(code, e.target)
                self.compile_expr(code, e.value)
                code.emit("ADD" if e.op == "+=" else "SUB")
            code.emit("DUP")
            slot = code.resolve(e.target.name)
            if slot is not None:
                code.emit("STORE", slot)
            else:
                code.emit("GSTORE", e.target.name)
        elif isinstance(e.target, A.Index):
            self.compile_expr(code, e.target.obj)
            self.compile_expr(code, e.target.index)
            if e.op == "=":
                self.compile_expr(code, e.value)
            else:
                code.emit("DUP2_INDEX")
                self.compile_expr(code, e.value)
                code.emit("ADD" if e.op == "+=" else "SUB")
            code.emit("STORE_INDEX")
        else:
            raise CompileError("invalid assignment target")


def compile_program(program):
    return Compiler(program).compile()


def disassemble(functions, order):
    lines = []
    for name in order + ["<main>"]:
        code = functions[name]
        lines.append(f"== {name} (params={code.nparams}, locals={len(code.locals)}) ==")
        for i, (op, arg) in enumerate(code.code):
            extra = ""
            if op == "CONST":
                extra = f" ; {code.consts[arg]!r}"
            lines.append(f"{i:4d}  {op:<18} {arg if arg is not None else ''}{extra}")
    return "\n".join(lines)
