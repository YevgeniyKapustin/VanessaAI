"""A word without its ending, so that «дачу» meets «даче» and «кот» not «который»."""

from __future__ import annotations

import re
from functools import lru_cache

# Case, number and adjective endings, the longest first.
_ENDING_LIST = (
    "иями ями ами ого его ому ему ими ыми иях иям ией ах ях ам ям ом ем ой ей ою ею "
    "ов ев ий ый ая яя ое ее ые ие ую юю их ых им ым ия ии ию ья ье ью ьи "
    "а я о е и ы у ю ь й"
)
_ENDINGS = sorted(_ENDING_LIST.split(), key=len, reverse=True)
# Said all the time: they bring nothing back by themselves.
_COMMON_LIST = (
    "а без бы был была были было буду будет будут в вам вас ваш ведь во вот все всего "
    "всех всем вы где да давай даже для до его ее если есть еще же за зачем здесь и из "
    "или им их к как какая какие какой когда кого которая которое которые который кто "
    "куда ли мне меня может можно мой мы на над нам нас наш не него нее нет ни них но "
    "ну нужно надо о об он она они оно от очень по под потом почему при привет про "
    "просто раз с свой свое себя сегодня сейчас сделать делать так также там твой тебе "
    "тебя то тоже только тот тут ты у уже хочу хотеть чего чем что чтобы эта эти это "
    "этот я ага ок спасибо завтра вчера взять брать знать знаю могу "
    "all and are but can for how not that the this was what when why with you"
)
COMMON = frozenset(_COMMON_LIST.split())
# Shorter words are left alone, and an ending leaves so many letters of one.
_SHORTEST = 3
_WORD = re.compile(r"\w+")


def words(text: str) -> list[str]:
    return _WORD.findall(text.casefold().replace("ё", "е"))


@lru_cache(maxsize=65536)
def stem(word: str, keep: int = _SHORTEST) -> str:
    """``keep``: letters that stay, fewer for a name."""
    if word.isascii():
        plural = (
            len(word) > _SHORTEST and word.endswith("s") and not word.endswith("ss")
        )
        return word[:-1] if plural else word
    for ending in _ENDINGS:
        if word.endswith(ending) and len(word) - len(ending) >= keep:
            return word[: -len(ending)]
    return word


_COMMON_STEMS = frozenset(map(stem, COMMON))


def stems(text: str) -> set[str]:
    """What a text is about: its words of three letters and more, the common aside."""
    found = {stem(word) for word in words(text) if len(word) >= _SHORTEST}
    return found - _COMMON_STEMS


def alike(one: str, other: str, aside: frozenset[str] = frozenset()) -> float:
    """From 0 to 1: how much of the shorter text stands in the other one.

    One word in common says nothing yet. ``aside``: stems that do not count.
    """
    first, second = stems(one) - aside, stems(other) - aside
    common = len(first & second)
    return common / min(len(first), len(second)) if common > 1 else 0.0


def told(one: str, other: str) -> float:
    """From 0 to 1: how much of the first text the other one tells."""
    first = stems(one)
    common = len(first & stems(other))
    return common / len(first) if common > 1 else 0.0
