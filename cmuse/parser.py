"""CMuse recursive-descent parser."""
from . import ast_nodes as A
from .lexer import tokenize

TYPES = {"int", "float", "bool", "str", "void"}


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, toks):
        self.toks = toks
        self.pos = 0

    def peek(self, k=0):
        return self.toks[min(self.pos + k, len(self.toks) - 1)]

    def next(self):
        t = self.toks[self.pos]
        self.pos += 1
        return t

    def err(self, msg):
        t = self.peek()
        raise ParseError(f"{t.line}:{t.col}: {msg} (got {t.kind} {t.value!r})")

    def accept(self, value):
        t = self.peek()
        if t.kind in ("OP", "KW") and t.value == value:
            self.next()
            return True
        return False

    def expect(self, value):
        if not self.accept(value):
            self.err(f"expected {value!r}")

    def at_type(self):
        t = self.peek()
        return t.kind == "KW" and t.value in TYPES

    def decl_name_index(self):
        """Index offset of the identifier in a declaration starting here, or -1."""
        if not self.at_type():
            return -1
        i = 1
        if self.peek(i).value == "[" and self.peek(i + 1).value == "]":
            i += 2
        return i if self.peek(i).kind == "IDENT" else -1

    def parse_type(self):
        t = self.next()
        if t.value not in TYPES:
            self.err("expected a type")
        name = t.value
        if self.accept("["):
            self.expect("]")
            name += "[]"
        return name

    # ---------- program ----------
    def parse_program(self):
        items = []
        while self.peek().kind != "EOF":
            di = self.decl_name_index()
            if di > 0 and self.peek(di + 1).value == "(":
                items.append(self.parse_funcdef())
            else:
                items.append(self.parse_stmt())
        return A.Program(items)

    def parse_funcdef(self):
        ret = self.parse_type()
        name = self.next().value
        self.expect("(")
        params = []
        if not self.accept(")"):
            while True:
                ptype = self.parse_type()
                pname = self.next()
                if pname.kind != "IDENT":
                    self.err("expected parameter name")
                params.append((ptype, pname.value))
                if self.accept(")"):
                    break
                self.expect(",")
        body = self.parse_block()
        return A.FuncDef(ret, name, params, body)

    def parse_block(self):
        self.expect("{")
        stmts = []
        while not self.accept("}"):
            if self.peek().kind == "EOF":
                self.err("unterminated block")
            stmts.append(self.parse_stmt())
        return stmts

    def maybe_semi(self):
        self.accept(";")

    # ---------- statements ----------
    def parse_stmt(self):
        t = self.peek()
        if t.value == "{":
            return A.Block(self.parse_block())
        if t.kind == "KW" and t.value == "if":
            self.next(); self.expect("(")
            cond = self.parse_expr(); self.expect(")")
            then = self.parse_block() if self.peek().value == "{" else [self.parse_stmt()]
            otherwise = []
            if self.accept("else"):
                if self.peek().value == "if":
                    otherwise = [self.parse_stmt()]
                elif self.peek().value == "{":
                    otherwise = self.parse_block()
                else:
                    otherwise = [self.parse_stmt()]
            return A.If(cond, then, otherwise)
        if t.kind == "KW" and t.value == "while":
            self.next(); self.expect("(")
            cond = self.parse_expr(); self.expect(")")
            body = self.parse_block() if self.peek().value == "{" else [self.parse_stmt()]
            return A.While(cond, body)
        if t.kind == "KW" and t.value == "for":
            self.next(); self.expect("(")
            init = None
            if not self.accept(";"):
                init = self.parse_simple_no_semi()
                self.expect(";")
            cond = None
            if not self.accept(";"):
                cond = self.parse_expr()
                self.expect(";")
            step = None
            if self.peek().value != ")":
                step = self.parse_expr()
            self.expect(")")
            body = self.parse_block() if self.peek().value == "{" else [self.parse_stmt()]
            return A.For(init, cond, step, body)
        if t.kind == "KW" and t.value == "return":
            self.next()
            value = None
            if self.peek().value not in (";", "}"):
                value = self.parse_expr()
            self.maybe_semi()
            return A.Return(value)
        if t.kind == "KW" and t.value == "break":
            self.next(); self.maybe_semi()
            return A.Break()
        if t.kind == "KW" and t.value == "continue":
            self.next(); self.maybe_semi()
            return A.Continue()
        if t.kind == "KW" and t.value == "let":
            self.next()
            name = self.next()
            if name.kind != "IDENT":
                self.err("expected variable name after let")
            init = None
            if self.accept("="):
                init = self.parse_expr()
            self.maybe_semi()
            return A.VarDecl(None, name.value, init)
        if self.decl_name_index() > 0:
            return self.parse_vardecl()
        expr = self.parse_expr()
        self.maybe_semi()
        return A.ExprStmt(expr)

    def parse_vardecl(self):
        type_name = self.parse_type()
        name = self.next().value
        init = None
        if self.accept("="):
            init = self.parse_expr()
        self.maybe_semi()
        return A.VarDecl(type_name, name, init)

    def parse_simple_no_semi(self):
        if self.decl_name_index() > 0:
            type_name = self.parse_type()
            name = self.next().value
            init = None
            if self.accept("="):
                init = self.parse_expr()
            return A.VarDecl(type_name, name, init)
        if self.peek().value == "let":
            self.next()
            name = self.next().value
            init = None
            if self.accept("="):
                init = self.parse_expr()
            return A.VarDecl(None, name, init)
        return A.ExprStmt(self.parse_expr())

    # ---------- expressions ----------
    def parse_expr(self):
        return self.parse_assign()

    def parse_assign(self):
        left = self.parse_or()
        t = self.peek()
        if t.kind == "OP" and t.value in ("=", "+=", "-="):
            op = self.next().value
            if not isinstance(left, (A.Name, A.Index)):
                self.err("invalid assignment target")
            value = self.parse_assign()
            return A.Assign(left, op, value)
        return left

    def _binlevel(self, sub, ops):
        left = sub()
        while self.peek().kind == "OP" and self.peek().value in ops:
            op = self.next().value
            right = sub()
            left = A.Binary(op, left, right)
        return left

    def parse_or(self):
        return self._binlevel(self.parse_and, {"||"})

    def parse_and(self):
        return self._binlevel(self.parse_eq, {"&&"})

    def parse_eq(self):
        return self._binlevel(self.parse_rel, {"==", "!="})

    def parse_rel(self):
        return self._binlevel(self.parse_add, {"<", "<=", ">", ">="})

    def parse_add(self):
        return self._binlevel(self.parse_mul, {"+", "-"})

    def parse_mul(self):
        return self._binlevel(self.parse_unary, {"*", "/", "%"})

    def parse_unary(self):
        t = self.peek()
        if t.kind == "OP" and t.value in ("-", "!"):
            self.next()
            return A.Unary(t.value, self.parse_unary())
        if t.kind == "OP" and t.value in ("++", "--"):
            self.next()
            operand = self.parse_unary()
            delta = A.Literal(1)
            op = "+" if t.value == "++" else "-"
            return A.Assign(operand, "=", A.Binary(op, operand, delta))
        return self.parse_postfix()

    def parse_postfix(self):
        expr = self.parse_primary()
        while True:
            if self.accept("["):
                idx = self.parse_expr()
                self.expect("]")
                expr = A.Index(expr, idx)
            elif self.peek().value in ("++", "--"):
                op = self.next().value
                delta = A.Literal(1)
                bop = "+" if op == "++" else "-"
                expr = A.Assign(expr, "=", A.Binary(bop, expr, delta))
            else:
                break
        return expr

    def parse_primary(self):
        t = self.next()
        if t.kind in ("INT", "FLOAT", "STR"):
            return A.Literal(t.value)
        if t.kind == "KW" and t.value in ("true", "false"):
            return A.Literal(t.value == "true")
        if t.kind == "KW" and t.value in ("int", "float", "str", "bool") and self.peek().value == "(":
            self.expect("(")
            arg = self.parse_expr()
            self.expect(")")
            return A.Call(t.value, [arg])
        if t.kind == "IDENT":
            if self.accept("("):
                args = []
                if not self.accept(")"):
                    while True:
                        args.append(self.parse_expr())
                        if self.accept(")"):
                            break
                        self.expect(",")
                return A.Call(t.value, args)
            return A.Name(t.value)
        if t.value == "(":
            expr = self.parse_expr()
            self.expect(")")
            return expr
        if t.value == "[":
            elems = []
            if not self.accept("]"):
                while True:
                    elems.append(self.parse_expr())
                    if self.accept("]"):
                        break
                    self.expect(",")
            return A.ArrayLit(elems)
        self.pos -= 1
        self.err("expected an expression")


def parse(src: str) -> A.Program:
    return Parser(tokenize(src)).parse_program()
