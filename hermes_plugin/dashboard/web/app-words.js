// The words of the mini app. One plugin is different bots, so nothing here says
// whether it is a he or a she.
window.Mini = window.Mini || {};
(function (Mini) {
  "use strict";
  const tg = (window.Telegram && window.Telegram.WebApp) || {};
  const user = (tg.initDataUnsafe && tg.initDataUnsafe.user) || {};
  const lang = String(user.language_code || navigator.language || "en").startsWith("ru") ? "ru" : "en";

  const WORDS = {
    en: {
      tabs: { brain: "Brain", now: "Now", memory: "Memory" }, today: "Today", yesterday: "Yesterday",
      loading: "Opening…",
      outside: "Open it from Telegram: the 🧠 button in the private chat with the bot.",
      closed: "Only the bot's owner can read this. If that is you, close the page and open it again.",
      failed: "No connection to the server. What you see may be old.",
      chat: "Answers in the chat", own: "On its own", sleep: "Asleep, going over the day",
      job: "Busy with a job", idle: "Online", lastSaid: "last message", none: "nothing said yet",
      doing: "Right now", said: "Last message", life: "Its day", heard: "Read in 24 hours", spoke: "Written in 24 hours",
      lastSleep: "Last sleep", ownToday: "Its own thoughts today", followed: "followed", noToday: "None yet.", ahead: "Ahead", noAhead: "Nothing ahead.", thoughts: "Latest thoughts",
      mind: "About itself and the world", user: "About you", noMemory: "Nothing remembered yet.", ago: "ago", now: "just now",
      min: "min", h: "h", d: "d",
    },
    ru: {
      tabs: { brain: "Мозг", now: "Сейчас", memory: "Память" }, today: "Сегодня", yesterday: "Вчера",
      loading: "Открываю…",
      outside: "Открой из Telegram: кнопка 🧠 в личке с ботом.",
      closed: "Это может читать только владелец бота. Если это ты, закрой страницу и открой снова.",
      failed: "Нет связи с сервером. На экране могут быть старые данные.",
      chat: "Отвечает в чате", own: "Занимается своим", sleep: "Спит и перебирает день",
      job: "Выполняет задание", idle: "На связи", lastSaid: "последнее сообщение", none: "сообщений ещё не было",
      doing: "Прямо сейчас", said: "Последнее сообщение", life: "День", heard: "Прочитано за сутки", spoke: "Написано за сутки",
      lastSleep: "Последний сон", ownToday: "Свои мысли за сегодня", followed: "сделано", noToday: "Пока не было.", ahead: "Впереди", noAhead: "Впереди ничего.", thoughts: "Последние мысли",
      mind: "О себе и мире", user: "О тебе", noMemory: "Пока ничего не запомнено.", ago: "назад", now: "только что",
      min: "мин", h: "ч", d: "дн",
    },
  };
  const STEPS = {
    en: { terminal: "in the terminal", execute_code: "running code", read_file: "reading a file", write_file: "writing a file", patch: "editing a file", search_files: "searching files", web_search: "searching the web", web_extract: "reading a page", vision_analyze: "looking at a picture", image_generate: "drawing", delegate_task: "a helper works", vanessa_say: "writing to a chat" },
    ru: { terminal: "работает в терминале", execute_code: "запускает код", read_file: "читает файл", write_file: "пишет файл", patch: "правит файл", search_files: "ищет в файлах", web_search: "ищет в сети", web_extract: "читает страницу", vision_analyze: "смотрит картинку", image_generate: "рисует", delegate_task: "работает помощник", vanessa_say: "пишет в чат" },
  };

  // ---------------------------------------------------------------- the brain
  const REGIONS = {
    en: {
      prefrontal: ["Prefrontal cortex", "Holds in mind what is going on, what is planned and whose answer is awaited. Decides what to say."],
      cortex: ["Association cortex", "Brings together all that is seen, heard and remembered, and thinks."],
      motor: ["Motor cortex", "Turns a decision into an act: takes a tool, makes a gesture."],
      broca: ["Broca's area", "Finds the words for what is to be said."],
      temporal: ["Temporal lobe", "Hears and understands the talk, knows people and what they are like."],
      occipital: ["Occipital cortex", "Sees what is in a picture."],
      cingulate: ["Cingulate cortex", "Thoughts wander here when there is nothing to do. It also notices its own slips."],
      basal: ["Basal ganglia", "Pick what to do at once and what to let pass. What went well draws again."],
      thalamus: ["Thalamus", "Meets every signal. A call always gets through, the rest depends on attention."],
      hypothalamus: ["Hypothalamus", "Keeps the inner clock, gathers tiredness and boredom."],
      reward: ["Nucleus accumbens", "Compares what was expected with what came out, and learns from the difference."],
      amygdala: ["Amygdala", "Answers with a feeling by itself. Moods and what is felt for each person grow from it."],
      hippocampus: ["Hippocampus", "Keeps the events of the day. What stirred stays longer, the rest fades. At night the important part goes to long memory."],
      cerebellum: ["Cerebellum", "Trains skills by their mistakes."],
      stem: ["Brainstem", "The rhythm that never stops. How much the whole brain notices depends on its tone."],
      spinal: ["Spinal cord", "Carries signals both ways: what comes in and what goes out."],
    },
    ru: {
      prefrontal: ["Префронтальная кора", "Держит в уме, что происходит, что задумано и чьего ответа ждать. Решает, что сказать."],
      cortex: ["Ассоциативная кора", "Сводит вместе всё, что видно, слышно и помнится, и думает."],
      motor: ["Моторная кора", "Превращает решение в действие: взять инструмент, сделать жест."],
      broca: ["Зона Брока", "Находит слова для того, что решено сказать."],
      temporal: ["Височная доля", "Слышит и понимает разговор, узнаёт людей и помнит, какие они."],
      occipital: ["Затылочная кора", "Видит, что на картинке."],
      cingulate: ["Поясная кора", "Здесь блуждают мысли, пока нет дел. Здесь же замечается свой промах."],
      basal: ["Базальные ядра", "Выбирают, что сделать сразу, а что пропустить. Удачное тянет повторить."],
      thalamus: ["Таламус", "Встречает каждый сигнал. Зов проходит всегда, остальное держится на внимании."],
      hypothalamus: ["Гипоталамус", "Держит внутренние часы, копит усталость и скуку."],
      reward: ["Прилежащее ядро", "Сравнивает, чего ждали, с тем, что вышло, и учится на разнице."],
      amygdala: ["Миндалина", "Отзывается чувством само. Отсюда настроение и отношение к каждому."],
      hippocampus: ["Гиппокамп", "Запоминает события дня. Что задело, держится крепче, остальное тускнеет. Ночью важное уходит в долгую память."],
      cerebellum: ["Мозжечок", "Оттачивает навыки на ошибках."],
      stem: ["Ствол мозга", "Ритм, который не останавливается. От его тонуса зависит, сколько замечает весь мозг."],
      spinal: ["Спинной мозг", "Проводит сигналы туда и обратно: что пришло и что уходит в ответ."],
    },
  };
  // The heading of each block the server sends, by its key.
  const BLOCKS = {
    en: {
      doing: "At it now", mean: "Planned", wait: "Waiting for an answer", reasoned: "Latest reasoning", tools: "Tools in 24 hours", gestures: "Latest reactions",
      said: "Meant and said", unsaid: "Not sent yet", known: "Knows", people: "People", looked: "Pictures", photos: "Seen lately", worlds: "Maps of worlds",
      verdicts: "Decisions in 24 hours", habits: "What draws and what holds back", decided: "Latest decisions", attention: "Messages in 24 hours", unnoticed: "Went unnoticed",
      pressure: "Sleepiness", boredom: "Boredom", clock: "Inner clock", came_out: "Better or worse than expected", hoped: "Expected of own messages", reactions: "Reactions received",
      feels: "Feels now", felt: "Already over", attitude: "What is felt for people", on_mind: "Left of the last day", days: "Days before", notes: "Notes", noted: "Latest notes",
      skills: "Skills", trained: "Changed lately", alertness: "Alertness", mood: "Mood", version: "Version", talks: "Talks of the week", thoughts: "Thoughts that came by themselves", slips: "Slips", missed: "Missed",
    },
    ru: {
      doing: "Сейчас в работе", mean: "Задумано", wait: "Ждёт ответа", reasoned: "Последние размышления", tools: "Инструменты за сутки", gestures: "Последние реакции",
      said: "Мысль и слова", unsaid: "Ещё не отправлено", known: "Знает", people: "Люди", looked: "Картинки", photos: "Что видно на последних", worlds: "Карты миров",
      verdicts: "Решения за сутки", habits: "К чему тянет, а что держит", decided: "Последние решения", attention: "Сообщения за сутки", unnoticed: "Прошло мимо внимания",
      pressure: "Сонливость", boredom: "Скука", clock: "Внутренние часы", came_out: "Лучше или хуже, чем ждалось", hoped: "Чего ждалось от своих сообщений", reactions: "Реакции в ответ",
      feels: "Чувства сейчас", felt: "Что уже отпустило", attitude: "Отношение к людям", on_mind: "Что осталось от последнего дня", days: "Дни до него", notes: "Заметки", noted: "Последние заметки",
      skills: "Навыки", trained: "Недавно менялись", alertness: "Бодрость", mood: "Настроение", version: "Версия", talks: "Разговоры за неделю", thoughts: "Мысли, которые пришли сами", slips: "Промахи", missed: "По кому скучает",
    },
  };
  // The names of what is counted, of the deeds that draw and of decisions.
  const NAMES = {
    en: {
      heard: "came", called: "called", caught: "noticed", unnoticed: "unnoticed", people: "people", portraits: "with a portrait", week: "in a week", peak: "most awake at", all: "in all",
      look_speak: "answer", look_said: "a word at once, then answer", look_wrote: "answer", look_react: "a reaction", look_pass: "let pass", look_failed: "the model did not answer",
      joined: "join in unasked", answered: "answer", first: "write first", sticker: "send a sticker", photo: "send a picture", voice: "send a voice note",
      event: "events", fact: "facts", glossary: "words", moment: "moments", quote: "quotes", recommendation: "advice",
    },
    ru: {
      heard: "пришло", called: "звали", caught: "замечено", unnoticed: "мимо", people: "людей", portraits: "с портретом", week: "за неделю", peak: "бодрее всего в", all: "всего",
      look_speak: "ответить", look_said: "сказать сразу и ответить", look_wrote: "ответить", look_react: "реакция", look_pass: "пропустить", look_failed: "модель не ответила",
      joined: "вступать в разговор", answered: "отвечать", first: "писать первым делом", sticker: "слать стикер", photo: "слать картинку", voice: "слать голосовое",
      event: "события", fact: "факты", glossary: "слова", moment: "моменты", quote: "цитаты", recommendation: "советы",
    },
  };
  // What happened at each step of a signal.
  const WAY = {
    en: {
      came: "A message comes in.", owner_only: "The owner's private message always gets through.", called: "Called by name: heard at once.", caught: "It caught the attention.",
      felt: "Something answers before any thought.", came_out: "It came out otherwise than expected.", slipped: "Notices a slip of its own.",
      look_speak: "A quick look: answer.", look_said: "A quick look: a word at once, then an answer.", look_wrote: "A quick look: answer.", look_react: "A quick look: a reaction is enough.", look_pass: "A quick look: let it pass.", look_failed: "The model did not answer, the message is passed by.",
      reasoned: "Thinks it over.", tools: "Takes tools.", point: "Gathers the thought and decides what to say.", words: "Finds the words.", went: "Goes out to the chat.",
    },
    ru: {
      came: "Пришло сообщение.", owner_only: "Личное сообщение владельца проходит всегда.", called: "Позвали: услышано сразу.", caught: "Зацепило внимание.",
      felt: "Отозвалось раньше всякой мысли.", came_out: "Вышло не так, как ждалось.", slipped: "Замечен свой промах.",
      look_speak: "Быстрый взгляд: ответить.", look_said: "Быстрый взгляд: сказать пару слов сразу и ответить.", look_wrote: "Быстрый взгляд: ответить.", look_react: "Быстрый взгляд: хватит реакции.", look_pass: "Быстрый взгляд: пройти мимо.", look_failed: "Модель не ответила, сообщение пропущено.",
      reasoned: "Размышляет.", tools: "Берёт инструменты.", point: "Собирает мысль и решает, что сказать.", words: "Находит слова.", went: "Уходит в чат.",
    },
  };
  const BRAIN = {
    en: {
      regions: "Regions", signals: "Signals", outside: "Outside", inside: "Inside", back: "Back", next: "Next", all: "All signals", of: "of", step: "step",
      no3d: "The 3D picture did not load. The regions are below.", quiet: "Quiet here so far.", noSignals: "No message has reached it yet.", pick: "Pick a message to see its way through the brain.",
      asleep: "Asleep since", wakes: "wakes at about", up: "Woken in the night, asleep since", awake: "Awake since", sleeps: "falls asleep at about", sleepy: "already sleepy",
      answered: "answered", passed: "not answered", privately: "private", on: "To", thought: "Meant", pulled: "Followed", cameOf: "Came of it", hoped: "Came", nothing: "nothing yet",
      wakesAt: "wakes here", sleepsAt: "sleeps here", went: "out", cameIn: "in", took: "Took", sec: "s", doing: "At it", mean: "Planned", wait: "Waits for", wants: "Wants to say", times: "times",
    },
    ru: {
      regions: "Отделы", signals: "Сигналы", outside: "Снаружи", inside: "Внутри", back: "Назад", next: "Дальше", all: "Все сигналы", of: "из", step: "шаг",
      no3d: "3D не загрузилось. Отделы можно выбрать ниже.", quiet: "Здесь пока тихо.", noSignals: "Сюда ещё не дошло ни одного сообщения.", pick: "Выбери сообщение и посмотри его путь через мозг.",
      asleep: "Спит с", wakes: "проснётся около", up: "Среди ночи разбудили, сон с", awake: "Не спит с", sleeps: "заснёт около", sleepy: "уже клонит в сон",
      answered: "есть ответ", passed: "без ответа", privately: "личка", on: "На", thought: "Мысль", pulled: "Потянуло", cameOf: "Вышло", hoped: "Пришло", nothing: "пока ничего",
      wakesAt: "здесь проснётся", sleepsAt: "здесь заснёт", went: "ушло", cameIn: "пришло", took: "Заняло", sec: "с", doing: "В работе", mean: "Задумано", wait: "Ждёт", wants: "Хочет сказать", times: "раз",
    },
  };
  Object.assign(Mini, {
    tg: tg, lang: lang, T: WORDS[lang], STEPS: STEPS[lang],
    REGIONS: REGIONS[lang], BLOCKS: BLOCKS[lang], NAMES: NAMES[lang], WAY: WAY[lang], B: BRAIN[lang],
  });
})(window.Mini);
