"""CMuse AST nodes."""
from dataclasses import dataclass, field


@dataclass
class Program:
    items: list  # FuncDef | statement nodes


@dataclass
class FuncDef:
    ret_type: str
    name: str
    params: list  # [(type, name)]
    body: list


@dataclass
class VarDecl:
    type_name: str | None  # None for `let`
    name: str
    init: object | None


@dataclass
class If:
    cond: object
    then: list
    otherwise: list


@dataclass
class While:
    cond: object
    body: list


@dataclass
class For:
    init: object | None
    cond: object | None
    step: object | None
    body: list


@dataclass
class Return:
    value: object | None


@dataclass
class Break:
    pass


@dataclass
class Continue:
    pass


@dataclass
class ExprStmt:
    expr: object


@dataclass
class Block:
    stmts: list


@dataclass
class Literal:
    value: object


@dataclass
class Name:
    name: str


@dataclass
class Binary:
    op: str
    left: object
    right: object


@dataclass
class Unary:
    op: str
    operand: object


@dataclass
class Assign:
    target: object  # Name | Index
    op: str         # = += -=
    value: object


@dataclass
class Call:
    callee: str
    args: list


@dataclass
class Index:
    obj: object
    index: object


@dataclass
class ArrayLit:
    elems: list
