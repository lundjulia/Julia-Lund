#!/usr/bin/env python3
"""The words the OWNER reads: the cut table, the storyboard and the QC report.

Only these front strings are translated. The rules, the research, the code and its comments stay in
English — they are instructions for the agent, not for the person.

Resolution order: --ui on the command line, REELS_UI in the environment, "ui_language" in
preferences.json, else "en". This is the language of the conversation and the documents, which has
nothing to do with the language spoken in the video (that is caption_language / scripts/lang.py).

Usage: ui.py            -> prints the resolved front language
"""
import sys, os, json

S = {
 "en": {
  "table_title": "Cut table — approval 1",
  "table_summary": "Source {src:.1f} s → edit **{dur:.1f} s** ({n} segments, {hard} hard cuts, {trims} pause trims).",
  "kept": "Kept (in order)",
  "dropped": "Dropped (restore any line by saying so)",
  "possible": "Possible fillers (short sounds between words that no transcript can classify; say 'cut 0:36' to remove one)",
  "possible_row": "- {t} (source {s:.2f}s): between \"{a}\" and \"{b}\", {d:.2f} s",
  "flagged": "Left as spoken, flagged",
  "length": "Length: {dur:.1f} s vs {target:.0f} s target ({sign}{over:.1f} s)",
  "length_order": "Not cut in this run (meaning). To reach {target:.0f} s, cut in this order (least loss first):",
  "loss_row": "- −{x:.1f} s (cum. {y:.1f} s): \"{text}\" — loss {loss}",
  "opens_on_speaker": "speaker on camera (the video always opens on them)",
  "optional": "OPTIONAL ",
  "title": "TITLE: ",
  "captions": "captions: ",
  "qc_title": "# QC report",
  "qc_video": "Video: `{f}`  duration {d:.2f} s",
  "qc_approved": "Storyboard approved {at} — {said}",
  "qc_not_approved": "**NOT APPROVED: no approved.json. This file must not be delivered.**",
  "qc_result": "Result: {ok}/{n} gates passed",
  "qc_blocking": "FAIL (blocking)",
  "qc_no_deliver": "**DO NOT DELIVER: {why}.** Fix it and render the next version, or tell the owner",
  "qc_no_deliver2": "exactly what failed and let them decide.",
  "qc_no_approval": "no storyboard approval",
  "sw_summary": "{n} suspect word(s) of {m}; median rate {med:.3f}s per letter",
  "sw_head": "| time | word | why |",
  "sw_ask": "Listen to each one before it goes on screen. Ask the owner: word or sound?",
  "sw_slow": "slow: {dur}s for {k} {kw} ({rate:.2f}s per letter vs {med:.2f} normal)",
  "sw_letters": "letters: looks like a sound, not a word",
  "sw_alone": "alone: {b:.2f}s before, {a:.2f}s after",
  "sw_name": "name: capitalised mid-sentence and not in must_names",
 },
 "ru": {
  "table_title": "Таблица монтажа — вариант 1 на одобрение",
  "table_summary": "Исходник {src:.1f} с → монтаж **{dur:.1f} с** ({n} фрагментов, склеек: {hard}, подрезок паузы: {trims}).",
  "kept": "Оставлено (по порядку)",
  "dropped": "Вырезано (скажи, какую строку вернуть)",
  "possible": "Возможные звуки-филлеры (короткие звуки между словами, их не различит ни одна расшифровка; скажи «вырежи 0:36»)",
  "possible_row": "- {t} (в исходнике {s:.2f} с): между «{a}» и «{b}», {d:.2f} с",
  "flagged": "Оставлено как сказано, с пометкой",
  "length": "Длительность: {dur:.1f} с при цели {target:.0f} с ({sign}{over:.1f} с)",
  "length_order": "Не сокращал — это смысл. Чтобы уложиться в {target:.0f} с, резать в таком порядке (сначала то, что дешевле):",
  "loss_row": "- −{x:.1f} с (станет {y:.1f} с): «{text}» — потеря: {loss}",
  "opens_on_speaker": "в кадре спикер (видео всегда начинается с него)",
  "optional": "НЕОБЯЗАТЕЛЬНО ",
  "title": "ТИТР: ",
  "captions": "субтитры: ",
  "qc_title": "# Отчёт проверки",
  "qc_video": "Видео: `{f}`  длительность {d:.2f} с",
  "qc_approved": "Сториборд одобрен {at} — {said}",
  "qc_not_approved": "**НЕ ОДОБРЕНО: файла approved.json нет. Этот файл отдавать нельзя.**",
  "qc_result": "Результат: пройдено {ok} из {n} проверок",
  "qc_blocking": "ПРОВАЛ (блокирует выдачу)",
  "qc_no_deliver": "**НЕ ОТДАВАТЬ: {why}.** Исправь и собери следующую версию — или скажи владельцу,",
  "qc_no_deliver2": "что именно не прошло, и пусть решает он.",
  "qc_no_approval": "сториборд не одобрен",
  "sw_summary": "Подозрительных слов: {n} из {m}; обычный темп {med:.3f} с на букву",
  "sw_head": "| время | слово | почему |",
  "sw_ask": "Послушай каждое, прежде чем оно попадёт на экран. Спроси владельца: слово или звук?",
  "sw_slow": "долгое: {dur} с на {k} {kw} ({rate:.2f} с на букву против {med:.2f} обычных)",
  "sw_letters": "буквы: похоже на звук, а не на слово",
  "sw_alone": "в одиночестве: {b:.2f} с до, {a:.2f} с после",
  "sw_name": "имя: с большой буквы в середине фразы, в списке must_names нет",
 },
}

def lang(argv=None):
    argv = sys.argv if argv is None else argv
    if "--ui" in argv:
        c = argv[argv.index("--ui") + 1].strip().lower()
        if c in S: return c
    c = os.environ.get("REELS_UI", "").strip().lower()
    if c in S: return c
    here = os.path.dirname(os.path.abspath(__file__))
    for p in ("preferences.json", os.path.join("..", "preferences.json"),
              # the package default: this copy of the skill ships with a front language of its own
              os.path.join(here, "..", "references", "preferences.example.json")):
        try:
            c = (json.load(open(p)).get("ui_language") or "").strip().lower()
            if c in S: return c
        except Exception:
            pass
    return "en"

def letters(n):
    """The word for "letters" with the right ending."""
    if lang() != "ru":
        return "letter" if n == 1 else "letters"
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11: return "букву"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14): return "буквы"
    return "букв"

_L = None
def t(key, **kw):
    global _L
    if _L is None: _L = lang()
    s = S.get(_L, S["en"]).get(key) or S["en"][key]
    return s.format(**kw) if kw else s

if __name__ == "__main__":
    print(lang())
