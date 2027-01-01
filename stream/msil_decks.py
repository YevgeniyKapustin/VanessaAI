"""Her deck: the ready ideas of the game, or one she puts together card by card.

  msil.py deck                       the deck she plays now, with the texts of its cards
  msil.py deck ideas                 every faction and its ready ideas
  msil.py deck take "Орден: Несокрушимый строй" "Мастера камня: Минное поле"   one or two factions, an idea of each
  msil.py deck cards                 every card that fits these factions
  msil.py deck swap "Ополченец" "Паладин" [N]   N copies of one card for another, all of them without N
"""
import json

# The game reads the factions and the deck from the storage of the page when it opens.
DECK_JS = r"""((op, args) => {
  const M = window.MSK, F = M.FACTIONS;
  const answer = (text, changed = false) => JSON.stringify({ text, changed });
  const plain = t => String(t).toLowerCase().replace(/ё/g, 'е').replace(/[«»]/g, '').replace(/\s+/g, ' ').trim();
  const named = (list, name) => list.find(x => plain(x.name) === plain(name));
  const load = k => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } };
  const key = pick => 'msk.deck.' + [...pick].sort().join('+');
  const save = (pick, deck) => {
    localStorage.setItem('msk.pick', JSON.stringify(pick));
    localStorage.setItem(key(pick), JSON.stringify(deck));
  };
  const factions = Object.entries(F).map(([id, f]) => ({ ...f, id }));
  const pick = (load('msk.pick') || []).filter(f => F[f]);
  const kept = load(key(pick));
  const deck = !pick.length ? null : kept && M.deckStat(pick, kept).ok ? kept : M.defaultDeck(pick);
  const card = c => `${c.name} ${'I'.repeat(c.lvl)}`
    + (c.type === 'soldier' ? ` ${c.atk}/${c.hp}, дальн. ${c.range}, ряды ${(c.rows || []).join(', ')}` : '') + ` — ${c.text}`;
  const describe = (pick, deck) => {
    const idea = f => (F[f].ideas.find(i => i.id === M.ideaIn(pick, deck, f)) || { name: 'своя сборка' }).name;
    const lines = [`Колода: ${pick.map(f => `${F[f].name}: ${idea(f)}`).join(' + ')}. Лидер: ${(M.leaderOf(pick) || {}).title || 'обычный'}.`];
    for (const [pile, title] of [['soldier', 'Солдаты'], ['spell', 'Заклинания']]) {
      const cards = Object.entries(deck[pile]).filter(x => x[1]).map(([id, n]) => ({ n, c: M.CARDS[id] })).sort((a, b) => a.c.lvl - b.c.lvl);
      lines.push(`${title}, ${cards.reduce((sum, x) => sum + x.n, 0)}:`, ...cards.map(x => `  ${x.n} × ${card(x.c)}`));
    }
    return lines.join('\n');
  };
  const pool = () => M.PILES.flatMap(pile => M.deckPool(pick, pile, deck).map(g => ({ ...g, pile })));

  if (op === 'ideas') return answer(factions.map(f => [`${f.name} — ${f.blurb}`, ...f.ideas.map(i => `  ${i.name}: ${i.idea}`)].join('\n')).join('\n'));
  if (op === 'take' || op === 'swap') {
    if (!document.querySelector('#overlay.on') || !document.querySelector('#startLeader')) return answer('Колоду меняют в меню, до начала партии.');
  }
  if (op === 'take') {
    const wanted = args.map(a => { const [f, ...idea] = String(a).split(':'); return { a, f: named(factions, f), idea: idea.join(':') }; });
    if (!wanted.length || wanted.length > 2) return answer('Нужна одна или две фракции: deck take "Фракция: Идея" "Фракция: Идея".');
    for (const w of wanted) {
      if (!w.f) return answer(`Такой фракции нет: ${w.a}. Есть: ${factions.map(f => f.name).join(', ')}.`);
      w.i = w.idea.trim() ? named(w.f.ideas, w.idea) : w.f.ideas[0];
      if (!w.i) return answer(`У фракции «${w.f.name}» идеи: ${w.f.ideas.map(i => i.name).join(', ')}.`);
    }
    const next = [...new Set(wanted.map(w => w.f.id))];
    if (next.length !== wanted.length) return answer('Фракции должны быть разные.');
    const made = M.ideaDeck(next, wanted.map(w => w.i.id)), stat = M.deckStat(next, made);
    if (!stat.ok) return answer('Так нельзя: ' + stat.why);
    save(next, made);
    return answer(describe(next, made), true);
  }
  if (!pick.length) return answer('Фракции не выбраны: deck ideas, потом deck take.');
  if (op === 'cards') {
    return answer(pool().map(g => [`${g.title}, ${g.pile === 'soldier' ? 'солдаты' : 'заклинания'}${g.max ? `, не больше ${g.max}` : ''}:`,
      ...g.cards.map(c => `  ${deck[g.pile][c.id] || 0} из ${M.maxCopies(c, pick, deck)} · ${card(c)}`)].join('\n')).join('\n'));
  }
  if (op === 'swap') {
    const mine = Object.keys({ ...deck.soldier, ...deck.spell }).map(id => M.CARDS[id]).filter(c => deck[M.pileOf(c)][c.id]);
    const out = named(mine, args[0] || ''), into = named(pool().flatMap(g => g.cards), args[1] || '');
    if (!out) return answer(`В колоде нет карты «${args[0] || ''}».`);
    if (!into) return answer(`К этим фракциям не подходит карта «${args[1] || ''}», все подходящие: deck cards.`);
    const pile = M.pileOf(out), have = deck[pile][out.id], n = args[2] === undefined ? have : Number(args[2]);
    if (M.pileOf(into) !== pile) return answer('Солдата меняют на солдата, заклинание на заклинание.');
    if (!Number.isInteger(n) || n < 1 || n > have) return answer(`«${out.name}» в колоде ${have}.`);
    const next = { soldier: { ...deck.soldier }, spell: { ...deck.spell } };
    next[pile][out.id] = have - n;
    if (!next[pile][out.id]) delete next[pile][out.id];
    next[pile][into.id] = (next[pile][into.id] || 0) + n;
    const stat = M.deckStat(pick, next);
    if (!stat.ok) return answer('Так нельзя: ' + stat.why);
    save(pick, next);
    return answer(describe(pick, next), true);
  }
  return op ? answer('Есть: deck, deck ideas, deck take, deck cards, deck swap.') : answer(describe(pick, deck));
})"""


def ask(args):
    """The script for one command; it answers with a text and whether the page must be opened anew."""
    op, *rest = args or [""]
    return f"{DECK_JS}({json.dumps(op)}, {json.dumps(rest)})"
