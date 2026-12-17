"""«Хватит», «не отвечай на это»: a message whose only point is that she stops.

The whole message has to say it. The same words inside a request («пиши сюда
каждую пятницу», «этого достаточно?») are a request like any other.
"""

import re

_STOP = (
    r"перестань|прекрати|заткнись|замолчи|помолчи|молчи|отстань|отвали|свали|"
    r"уйди|уходи|убирайся|сгинь|сгиньте|исчезни|исчезай|отключись|хватит|"
    r"достаточно|можешь (?:по)?молчать|закрой (?:контекст|диалог|сессию)|"
    r"(?:оставь|не трогай) (?:меня|нас)(?: в покое)?|не (?:отвечай|пиши)"
)
_AROUND = (
    r"ванесс\w*|vanessa|вс[её]|все|ну|да|ладно|блин|лучше|просто|уже|больше|"
    r"пожалуйста|спасибо|тебе|мне|нам|ему|ей|им|никому|на это|сюда|здесь|тут|"
    r"отсюда|от (?:меня|нас|него|не[её])|отвечать|писать|говорить|болтать|спамить"
)
_DISMISSAL = re.compile(
    rf"(?:(?:{_AROUND}) )*(?:{_STOP})(?: (?:{_STOP}|{_AROUND}))*", re.IGNORECASE
)
_NOT_WORDS = re.compile(r"[^\w?]+")


def is_dismissal_request(text: str) -> bool:
    return bool(_DISMISSAL.fullmatch(_NOT_WORDS.sub(" ", text).strip()))
