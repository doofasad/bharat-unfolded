"""Refuse a module that reads a name nothing defines.

On 24 Dec 2026 a run died with NameError: name 'YEAR' is not defined, inside the line checks, after a
writer had already been paid for a script. The reference had been in the file since the number
ceiling landed on 22 Dec and never fired, because it only runs for a line that carries a digit, and
every script until then had spelled its numbers in words. A run is an expensive way to find that.

Only uppercase module-level names are checked: they are this repo's convention for constants and
regexes, and they are the ones that go missing when a block is moved. Exit 1 names every one.
"""
import ast, builtins, sys


def missing(path):
    tree = ast.parse(open(path, encoding="utf-8").read(), path)
    defined = set(dir(builtins))
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            defined.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                defined.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, ast.arg):
            defined.add(n.arg)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            defined.add(n.name)
        elif isinstance(n, ast.Global):
            defined.update(n.names)
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            if n.id.isupper() and n.id not in defined:
                out.add(n.id)
    return sorted(out)


bad = 0
for path in sys.argv[1:]:
    names = missing(path)
    if names:
        bad = 1
        print("%s reads %s, which nothing defines" % (path, ", ".join(names)))
print("NAMES: %s" % ("FAIL" if bad else "PASS"))
sys.exit(bad)
