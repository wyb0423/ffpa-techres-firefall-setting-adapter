"""Small ordered Clausewitz reader for validation and scoped upstream edits."""
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re
TOKEN = re.compile(r'\s+|\#[^\n]*|"(?:\\.|[^"\\])*"|[{}]|(?:\?=|>=|<=|!=|=|>|<)|[^\s{}=<>!?#"]+')
OPERATORS = {'=', '?=', '>=', '<=', '!=', '>', '<'}
@dataclass
class Entry:
    key: str
    op: str | None
    value: object
    start: int
    end: int

def parse(text):
    tokens=[]
    pos=0
    for m in TOKEN.finditer(text.lstrip('\ufeff')):
        if m.start()!=pos:
            raise ValueError(f'Unparsed input near {text[pos:pos+30]!r}')
        pos=m.end()
        tok=m.group()
        if not tok.isspace() and not tok.startswith('#'):
            tokens.append((tok,m.start(),m.end()))
    if pos!=len(text.lstrip('\ufeff')):
        raise ValueError('Unparsed suffix')
    def block(i, nested):
        out=[]
        while i<len(tokens):
            key,start,end=tokens[i]; i+=1
            if key=='}':
                if not nested: raise ValueError('Unexpected closing brace')
                return out,i,end
            if key=='{' or key in OPERATORS: raise ValueError(f'Unexpected token {key!r} at {start}')
            if i<len(tokens) and tokens[i][0] in OPERATORS:
                op=tokens[i][0]; i+=1
                if i>=len(tokens): raise ValueError('Missing value')
                v,_,end=tokens[i];i+=1
                if v=='{': v,i,end=block(i,True)
                elif v=='}' or v in OPERATORS: raise ValueError(f'Missing value for {key!r} at {start}')
                out.append(Entry(key,op,v,start,end))
            else: out.append(Entry(key,None,None,start,end))
        if nested: raise ValueError('Unclosed block')
        return out,i,len(text)
    return block(0,False)[0]

def walk(entries):
    for e in entries:
        yield e
        if isinstance(e.value,list): yield from walk(e.value)

def child(entry,key):
    return next(e for e in entry.value if e.key==key)


ROOT = Path(__file__).resolve().parents[1]


@lru_cache(None)
def definitions(folder):
    result = {}
    for path in sorted((ROOT / "common" / folder).rglob("*.txt")):
        for obj in parse(path.read_text(encoding="utf-8-sig")):
            key = obj.key.split(":")[-1]
            assert key not in result or obj.key.startswith("REPLACE:"), (path, key)
            result[key] = obj
    return result


def bind(nodes, arguments):
    """Expand one scripted call with its actual arguments (including nested calls)."""
    def substitute(text):
        return re.sub(r"\$([A-Z_]+)\$", lambda m: arguments[m[1]], text)
    return [Entry(substitute(n.key), n.op,
                  bind(n.value, arguments) if isinstance(n.value, list) else
                  substitute(n.value) if isinstance(n.value, str) else None,
                  n.start, n.end) for n in nodes]
