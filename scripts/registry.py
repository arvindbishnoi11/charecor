"""registry.py — shared dispatch registry (avoids __main__ dual-module issue)."""
_DISPATCH = {}


def register(*names):
    def deco(fn):
        for n in names:
            _DISPATCH[n] = fn
        return fn
    return deco


def get(name):
    return _DISPATCH.get(name)


def all_names():
    return set(_DISPATCH)
