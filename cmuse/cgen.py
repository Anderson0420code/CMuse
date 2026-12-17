"""CMuse C backend: AST -> C99 source with a small tagged-value runtime."""
from . import ast_nodes as A
from .compiler import BUILTINS

RUNTIME = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

typedef struct Value Value;
struct Value {
    int tag; /* 0 null, 1 int, 2 float, 3 bool, 4 str, 5 array */
    int64_t i;
    double f;
    const char *s;
    Value *items;
    int len;
    int cap;
};

static Value v_null(void) { Value v = {0,0,0,0,0,0,0}; return v; }
static Value v_int(int64_t x) { Value v = {1,x,0,0,0,0,0}; return v; }
static Value v_float(double x) { Value v = {2,0,x,0,0,0,0}; return v; }
static Value v_bool(int x) { Value v = {3,x?1:0,0,0,0,0,0}; return v; }
static Value v_str(const char *x) { Value v = {4,0,0,x,0,0,0}; return v; }
static Value v_array(int n) {
    Value v = {5,0,0,0,0,n,n>0?n:4};
    v.items = (Value*)malloc(sizeof(Value)*v.cap);
    for (int k=0;k<n;k++) v.items[k]=v_null();
    return v;
}
static int v_truthy(Value v) {
    if (v.tag==0) return 0;
    if (v.tag==3) return v.i!=0;
    if (v.tag==1) return v.i!=0;
    if (v.tag==2) return v.f!=0;
    if (v.tag==4) return v.s && v.s[0];
    return 1;
}
static double v_num(Value v) { return v.tag==2 ? v.f : (double)v.i; }
static void v_tostr(Value v, char *buf, size_t n) {
    if (v.tag==0) snprintf(buf,n,"null");
    else if (v.tag==1) snprintf(buf,n,"%lld",(long long)v.i);
    else if (v.tag==2) { if (v.f==(int64_t)v.f) snprintf(buf,n,"%lld",(long long)v.f); else snprintf(buf,n,"%g",v.f); }
    else if (v.tag==3) snprintf(buf,n,"%s",v.i?"true":"false");
    else if (v.tag==4) snprintf(buf,n,"%s",v.s?v.s:"");
    else {
        size_t used = snprintf(buf,n,"[");
        for (int k=0;k<v.len && used<n;k++) {
            char tmp[256]; v_tostr(v.items[k],tmp,sizeof tmp);
            used += snprintf(buf+used,n-used,"%s%s",k?", ":"",tmp);
        }
        if (used<n) snprintf(buf+used,n-used,"]");
    }
}
static Value v_strval(Value v) {
    char buf[1024]; v_tostr(v,buf,sizeof buf);
    char *dup = (char*)malloc(strlen(buf)+1); strcpy(dup,buf);
    return v_str(dup);
}
static Value v_add(Value a, Value b) {
    if (a.tag==4 || b.tag==4) {
        char ba[1024], bb[1024]; v_tostr(a,ba,sizeof ba); v_tostr(b,bb,sizeof bb);
        char *r=(char*)malloc(strlen(ba)+strlen(bb)+1); strcpy(r,ba); strcat(r,bb);
        return v_str(r);
    }
    if (a.tag==5 && b.tag==5) {
        Value r=v_array(a.len+b.len);
        for (int k=0;k<a.len;k++) r.items[k]=a.items[k];
        for (int k=0;k<b.len;k++) r.items[a.len+k]=b.items[k];
        return r;
    }
    if (a.tag==2 || b.tag==2) return v_float(v_num(a)+v_num(b));
    return v_int(a.i+b.i);
}
static Value v_sub(Value a, Value b) { if (a.tag==2||b.tag==2) return v_float(v_num(a)-v_num(b)); return v_int(a.i-b.i); }
static Value v_mul(Value a, Value b) { if (a.tag==2||b.tag==2) return v_float(v_num(a)*v_num(b)); return v_int(a.i*b.i); }
static Value v_div(Value a, Value b) {
    if (v_num(b)==0) { fprintf(stderr,"division by zero\n"); exit(1); }
    if (a.tag==2||b.tag==2) return v_float(v_num(a)/v_num(b));
    return v_int(a.i/b.i);
}
static Value v_mod(Value a, Value b) {
    if (b.i==0) { fprintf(stderr,"modulo by zero\n"); exit(1); }
    return v_int(a.i%b.i);
}
static Value v_neg(Value a) { if (a.tag==2) return v_float(-a.f); return v_int(-a.i); }
static int v_eq(Value a, Value b) {
    if (a.tag==4 && b.tag==4) return strcmp(a.s?a.s:"",b.s?b.s:"")==0;
    if ((a.tag==1||a.tag==2||a.tag==3) && (b.tag==1||b.tag==2||b.tag==3)) return v_num(a)==v_num(b);
    if (a.tag==0 && b.tag==0) return 1;
    return 0;
}
static Value v_index(Value a, Value idx) {
    int64_t k = idx.i;
    if (a.tag==5) {
        if (k<0||k>=a.len) { fprintf(stderr,"index out of bounds\n"); exit(1); }
        return a.items[k];
    }
    if (a.tag==4) {
        char tmp[2] = {a.s[k],0}; char *r=(char*)malloc(2); strcpy(r,tmp); return v_str(r);
    }
    fprintf(stderr,"value is not indexable\n"); exit(1);
}
static Value v_store_index(Value a, Value idx, Value val) {
    int64_t k = idx.i;
    if (a.tag!=5 || k<0 || k>=a.len) { fprintf(stderr,"index out of bounds\n"); exit(1); }
    a.items[k]=val; return val;
}
static void v_print(Value v) { char buf[1024]; v_tostr(v,buf,sizeof buf); fputs(buf,stdout); }
static Value v_push(Value a, Value x) {
    if (a.len>=a.cap) { a.cap=a.cap?a.cap*2:4; a.items=(Value*)realloc(a.items,sizeof(Value)*a.cap); }
    a.items[a.len++]=x; return a;
}
static Value v_pop(Value a) { return a.items[--a.len]; }
'''


def c_escape(s: str) -> str:
    out = []
    for ch in s:
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        else:
            out.append(ch)
    return "".join(out)


class CGen:
    def __init__(self, program):
        self.program = program
        self.funcs = {}
        self.globals = []
        self.counter = 0
        self.scopes = []
        self.lines = []

    def fresh(self, name):
        self.counter += 1
        return f"v_{name}_{self.counter}"

    def resolve(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        if name not in self.globals:
            self.globals.append(name)
        return f"g_{name}"

    def declare(self, name):
        mangled = self.fresh(name)
        self.scopes[-1][name] = mangled
        return mangled

    def emit(self, line, indent=1):
        self.lines.append("    " * indent + line)

    def generate(self):
        for item in self.program.items:
            if isinstance(item, A.FuncDef):
                self.funcs[item.name] = item
        # first pass to collect globals
        self.scopes = [{}]
        body = []
        has_stmts = False
        for item in self.program.items:
            if not isinstance(item, A.FuncDef):
                has_stmts = True
        # generate functions first (collects globals), then main body
        func_code = []
        for name, fn in self.funcs.items():
            func_code.append(self.gen_func(fn))
        main_code = self.gen_main(has_stmts)
        out = ["/* Generated by CMuse compiler (C backend) */", RUNTIME]
        for name, fn in self.funcs.items():
            params = ", ".join(f"Value p_{p}" for _t, p in fn.params) or "void"
            out.append(f"static Value fn_{name}({params});")
        for g in self.globals:
            out.append(f"static Value g_{g};")
        out.append("")
        out.extend(func_code)
        out.append(main_code)
        return "\n".join(out) + "\n"

    def gen_func(self, fn):
        self.scopes = [{}]
        self.lines = []
        params = []
        for _t, p in fn.params:
            mangled = self.declare(p)
            params.append(f"Value {mangled}")
        header = f"static Value fn_{fn.name}({', '.join(params) if params else 'void'}) {{"
        for s in fn.body:
            self.gen_stmt(s, 1)
        self.emit("return v_null();", 1)
        return header + "\n" + "\n".join(self.lines) + "\n}\n"

    def gen_main(self, has_stmts):
        self.scopes = [{}]
        self.lines = []
        for g in list(self.globals):
            self.emit(f"g_{g} = v_null();", 1)
        for item in self.program.items:
            if not isinstance(item, A.FuncDef):
                self.gen_stmt(item, 1)
        if not has_stmts and "main" in self.funcs:
            self.emit("fn_main();", 1)
        self.emit("return 0;", 1)
        return "int main(void) {\n" + "\n".join(self.lines) + "\n}\n"

    def gen_block(self, stmts, indent):
        self.scopes.append({})
        for s in stmts:
            self.gen_stmt(s, indent)
        self.scopes.pop()

    def gen_stmt(self, s, indent):
        if isinstance(s, A.Block):
            self.emit("{", indent)
            self.gen_block(s.stmts, indent + 1)
            self.emit("}", indent)
        elif isinstance(s, A.VarDecl):
            mangled = self.declare(s.name)
            init = self.gen_expr(s.init) if s.init is not None else "v_null()"
            self.emit(f"Value {mangled} = {init};", indent)
        elif isinstance(s, A.ExprStmt):
            self.emit(f"(void)({self.gen_expr(s.expr)});", indent)
        elif isinstance(s, A.If):
            self.emit(f"if (v_truthy({self.gen_expr(s.cond)})) {{", indent)
            self.gen_block(s.then, indent + 1)
            if s.otherwise:
                self.emit("} else {", indent)
                self.gen_block(s.otherwise, indent + 1)
            self.emit("}", indent)
        elif isinstance(s, A.While):
            self.emit(f"while (v_truthy({self.gen_expr(s.cond)})) {{", indent)
            self.gen_block(s.body, indent + 1)
            self.emit("}", indent)
        elif isinstance(s, A.For):
            self.scopes.append({})
            init = ""
            if s.init is not None:
                if isinstance(s.init, A.VarDecl):
                    mangled = self.declare(s.init.name)
                    iv = self.gen_expr(s.init.init) if s.init.init is not None else "v_null()"
                    init = f"Value {mangled} = {iv}"
                else:
                    init = self.gen_expr(s.init.expr)
            cond = f"v_truthy({self.gen_expr(s.cond)})" if s.cond is not None else "1"
            step = self.gen_expr(s.step) if s.step is not None else ""
            self.emit(f"for ({init}; {cond}; {step}) {{", indent)
            self.gen_block(s.body, indent + 1)
            self.emit("}", indent)
            self.scopes.pop()
        elif isinstance(s, A.Return):
            val = self.gen_expr(s.value) if s.value is not None else "v_null()"
            self.emit(f"return {val};", indent)
        elif isinstance(s, A.Break):
            self.emit("break;", indent)
        elif isinstance(s, A.Continue):
            self.emit("continue;", indent)
        else:
            raise ValueError(f"unknown statement {s!r}")

    def gen_expr(self, e):
        if isinstance(e, A.Literal):
            v = e.value
            if v is None:
                return "v_null()"
            if v is True:
                return "v_bool(1)"
            if v is False:
                return "v_bool(0)"
            if isinstance(v, int):
                return f"v_int({v})"
            if isinstance(v, float):
                return f"v_float({v!r})"
            if isinstance(v, str):
                return f'v_str("{c_escape(v)}")'
        if isinstance(e, A.Name):
            return self.resolve(e.name)
        if isinstance(e, A.ArrayLit):
            tmp = self.fresh("arr")
            parts = [f"({{ Value {tmp} = v_array({len(e.elems)});"]
            for i, el in enumerate(e.elems):
                parts.append(f"{tmp}.items[{i}] = {self.gen_expr(el)};")
            parts.append(f"{tmp}; }})")
            return " ".join(parts)
        if isinstance(e, A.Index):
            return f"v_index({self.gen_expr(e.obj)}, {self.gen_expr(e.index)})"
        if isinstance(e, A.Unary):
            inner = self.gen_expr(e.operand)
            return f"v_neg({inner})" if e.op == "-" else f"v_bool(!v_truthy({inner}))"
        if isinstance(e, A.Binary):
            return self.gen_binary(e)
        if isinstance(e, A.Assign):
            return self.gen_assign(e)
        if isinstance(e, A.Call):
            return self.gen_call(e)
        raise ValueError(f"unknown expression {e!r}")

    def gen_binary(self, e):
        l = self.gen_expr(e.left)
        r = self.gen_expr(e.right)
        if e.op == "&&":
            return f"(v_truthy({l}) ? v_bool(v_truthy({r})) : v_bool(0))"
        if e.op == "||":
            return f"(v_truthy({l}) ? v_bool(1) : v_bool(v_truthy({r})))"
        ops = {"+": "v_add", "-": "v_sub", "*": "v_mul", "/": "v_div", "%": "v_mod"}
        if e.op in ops:
            return f"{ops[e.op]}({l}, {r})"
        if e.op == "==":
            return f"v_bool(v_eq({l}, {r}))"
        if e.op == "!=":
            return f"v_bool(!v_eq({l}, {r}))"
        cmp_ops = {"<": "<", "<=": "<=", ">": ">", ">=": ">="}
        return f"v_bool(v_num({l}) {cmp_ops[e.op]} v_num({r}))"

    def gen_assign(self, e):
        if isinstance(e.target, A.Name):
            target = self.resolve(e.target.name)
            if e.op == "=":
                return f"({target} = {self.gen_expr(e.value)})"
            fn = "v_add" if e.op == "+=" else "v_sub"
            return f"({target} = {fn}({target}, {self.gen_expr(e.value)}))"
        # Index target
        obj = self.gen_expr(e.target.obj)
        idx = self.gen_expr(e.target.index)
        if e.op == "=":
            val = self.gen_expr(e.value)
        else:
            fn = "v_add" if e.op == "+=" else "v_sub"
            val = f"{fn}(v_index({obj}, {idx}), {self.gen_expr(e.value)})"
        return f"v_store_index({obj}, {idx}, {val})"

    def gen_call(self, e):
        args = [self.gen_expr(a) for a in e.args]
        if e.callee in self.funcs:
            return f"fn_{e.callee}({', '.join(args)})"
        if e.callee == "print":
            parts = " ".join(f"v_print({a});" for a in args)
            return f"({{ {parts} v_null(); }})"
        if e.callee == "println":
            parts = []
            for i, a in enumerate(args):
                if i:
                    parts.append('fputs(" ", stdout);')
                parts.append(f"v_print({a});")
            parts.append('fputs("\\n", stdout);')
            return f"({{ {' '.join(parts)} v_null(); }})"
        if e.callee == "len":
            return f"v_int({args[0]}.tag==4 ? (int64_t)strlen({args[0]}.s) : {args[0]}.len)"
        if e.callee == "str":
            return f"v_strval({args[0]})"
        if e.callee == "int":
            return f"v_int({args[0]}.tag==4 ? atoll({args[0]}.s) : (int64_t)v_num({args[0]}))"
        if e.callee == "float":
            return f"v_float({args[0]}.tag==4 ? atof({args[0]}.s) : v_num({args[0]}))"
        if e.callee == "push":
            return f"v_push({args[0]}, {args[1]})"
        if e.callee == "pop":
            return f"v_pop({args[0]})"
        if e.callee == "exit":
            code = f"(int)v_num({args[0]})" if args else "0"
            return f"({{ exit({code}); v_null(); }})"
        raise ValueError(f"unknown function {e.callee}")


def generate_c(program) -> str:
    return CGen(program).generate()
