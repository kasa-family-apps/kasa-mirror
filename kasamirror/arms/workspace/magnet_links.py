# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Who is linked to whom (MANYETIK-PENCERE-FIKRI-01). One link is one pair of windows: it is made and undone on its own, never as part of a "group object". A group is only what
the links add up to (the windows that can reach each other through links), so when a link goes the groups are worked out again from the links that are left.

A pair that was unlinked by the user is `held`: it is not linked again just because the two windows still touch; the hold ends when the user has moved them apart (release())."""
from __future__ import annotations


class Links:
    def __init__(self):
        self._pairs: dict = {}               # frozenset({a, b}) -> (a, side): the window that was named first and the edge of it that touches the other ("right", "left", "bottom", "top")
        self._held: set = set()

    @staticmethod
    def _key(a, b):
        return frozenset((a, b))

    def link(self, a, b, side: str = "") -> bool:
        """Link two windows. False when they are the same window or the pair is held."""
        k = self._key(a, b)
        if a == b or k in self._held:
            return False
        self._pairs[k] = (a, side)
        return True

    def unlink(self, a, b) -> bool:
        """The user undid this link: only this pair is separated; the pair is held until it has been moved apart."""
        k = self._key(a, b)
        if k not in self._pairs:
            return False
        del self._pairs[k]
        self._held.add(k)
        return True

    def drop(self, a, b) -> bool:
        """A pair stopped touching because one of the two was resized on its own (the main window): the link goes without a hold (nobody pulled them apart on purpose)."""
        return self._pairs.pop(self._key(a, b), None) is not None

    def remove(self, w) -> list:
        """A window is gone (closed, back in the main window, maximised ...): its links and holds disappear. Returns the windows that were linked to it."""
        mates = [next(iter(k - {w})) for k in self._pairs if w in k]
        for k in [k for k in self._pairs if w in k]:
            del self._pairs[k]
        self._held = {k for k in self._held if w not in k}
        return mates

    def linked(self, a, b) -> bool:
        return self._key(a, b) in self._pairs

    def held(self, a, b) -> bool:
        return self._key(a, b) in self._held

    def release(self, a, b) -> None:
        self._held.discard(self._key(a, b))

    def held_pairs(self) -> list:
        return [tuple(k) for k in self._held]

    def pairs(self) -> list:
        """[(a, b, side)] with `side` the edge of `a` that touches `b`."""
        return [(a, next(iter(k - {a})), side) for k, (a, side) in self._pairs.items()]

    def neighbours(self, w) -> list:
        return [next(iter(k - {w})) for k in self._pairs if w in k]

    def group(self, w) -> set:
        """The windows reachable from `w` through links (w included)."""
        seen, todo = {w}, [w]
        while todo:
            for n in self.neighbours(todo.pop()):
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        return seen
