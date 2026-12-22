#!/usr/bin/env python3
"""Find format strings whose placeholders and values do not match.

Two classes, both of which have already shipped a bug:
  - a %-format string with N placeholders and a different number of values, which raises at the
    moment it runs, so the path is dead until someone happens to exercise it;
  - a %d or %s sitting in a string that is never formatted, which sends the placeholder itself to the
    model or to the file.

The first is found by reading the syntax tree, so it cannot be fooled by string concatenation: two
adjacent literals are one string to Python and are counted as one here. The second is a plain scan for
a placeholder in a literal that no % follows on the same statement, reported as a hint rather than a
failure because a printed example can legitimately contain one.

Usage: python3 tools/format_scan.py [--quiet]
Exit 1 if a mismatch is found.
"""
import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
# A % that follows a digit is a percentage ("80% of the runtime"), not a placeholder.
SPEC = re.compile(r"(?<!\d)%(?:\([^)]*\))?[-+ #0]*\d*(?:\.\d+)?[diouxXeEfFgGcrsa%]")


def count_specs(fmt):
    # An escaped %% is a literal percent, and "20%% of" would otherwise read as "% o" (an octal
    # conversion with a space flag). Replace the pair before counting.
    return len(SPEC.findall(fmt.replace('%%', '\x00')))


def literal(node):
    """The whole string of a literal, including adjacent-literal concatenation, or None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return ''.join(v.value for v in node.values
                       if isinstance(v, ast.Constant) and isinstance(v.value, str))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = literal(node.left), literal(node.right)
        return None if left is None or right is None else left + right
    return None


def scan(path):
    problems = []
    try:
        tree = ast.parse(open(path, encoding='utf-8').read(), filename=path)
    except SyntaxError as e:
        return [("%s:%s" % (path, e.lineno), "does not parse: %s" % e.msg)]
    for node in ast.walk(tree):
        if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod)):
            continue
        fmt = literal(node.left)
        if fmt is None or '%' not in fmt:
            continue
        want = count_specs(fmt)
        if want == 0:
            continue
        right = node.right
        if isinstance(right, ast.Tuple):
            have = len(right.elts)
        elif isinstance(right, ast.Dict):
            have = None            # named placeholders: counted by name below
        else:
            have = 1
        if have is None:
            names = set(re.findall(r"%\(([^)]+)\)", fmt))
            given = {k.value for k in right.keys if isinstance(k, ast.Constant)}
            if names - given:
                problems.append(("%s:%d" % (path, node.lineno),
                                 "named placeholders %s not supplied" % sorted(names - given)))
            continue
        if want != have:
            problems.append(("%s:%d" % (path, node.lineno),
                             "%d placeholder(s), %d value(s): %r" % (want, have, fmt[:70])))
    return problems


def unformatted(path):
    """A literal carrying a placeholder that is never formatted: it reaches the model or the file as
    "%d". Found in the syntax tree, because a placeholder inside a string that is later %-formatted
    looks exactly the same as one that is not."""
    hints = []
    try:
        tree = ast.parse(open(path, encoding='utf-8').read(), filename=path)
    except SyntaxError:
        return hints
    formatted = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            for sub in ast.walk(node.left):
                formatted.add(id(sub))
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if id(node) in formatted or '%' not in node.value:
            continue
        if count_specs(node.value):
            hints.append("%s:%d: %r" % (path, node.lineno, node.value[:90]))
    return hints


def main():
    quiet = '--quiet' in sys.argv
    files = sorted(os.path.join(ROOT, f) for f in os.listdir(ROOT) if f.endswith('.py'))
    found, hints = [], []
    for f in files:
        found += scan(f)
        hints += unformatted(f)
    for where, why in found:
        print("MISMATCH %s %s" % (where, why))
    if not quiet:
        for h in hints:
            print("HINT     %s" % h)
    print("\n%d file(s) scanned, %d mismatch(es), %d hint(s)" % (len(files), len(found), len(hints)))
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
