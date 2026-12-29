"""Markdown of an answer as pieces of text with style names. No GTK in this module.

A piece is (text, styles). A style is a word ("bold", "code", ...) or, for a list
item, the tuple ("item", level, marker). The window turns styles into text tags.
Everything goes line by line, because an answer arrives piece by piece.
"""

import re
import textwrap

from .audio import split_sentences

FENCE = re.compile(r"\s*(`{3,}|~{3,})(.*)")
HEADING = re.compile(r"\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
ITEM = re.compile(r"(\s*)([-*+]|\d{1,3}[.)])\s+(.*)")
RULE = re.compile(r"\s*([-*_])\s*(\1\s*){2,}$")
QUOTE = re.compile(r"\s{0,3}>\s?(.*)")
TABLE_LINE = re.compile(r"\s*\|?[\s:|-]*-[\s:|-]*\|?\s*$")
INLINE = re.compile(
    r"\\(?P<escaped>[\\`*_{}\[\]()#+.!|~<>-])"
    r"|(?P<ticks>`+)(?P<code>.+?)(?<!`)(?P=ticks)(?!`)"
    r"|!?\[(?P<label>[^\]]*)\]\((?P<address>[^)\s]*)[^)]*\)"
    r"|\*\*\*(?=\S)(?P<both>.+?)(?<=\S)\*\*\*"
    r"|\*\*(?=\S)(?P<bold>.+?)(?<=\S)\*\*(?!\*)"
    r"|(?<!\w)__(?=\S)(?P<bold2>.+?)(?<=\S)__(?!\w)"
    r"|\*(?=[^\s*])(?P<italic>.+?)(?<=[^\s*])\*"
    r"|(?<!\w)_(?=[^\s_])(?P<italic2>.+?)(?<=[^\s_])_(?!\w)"
    r"|~~(?=\S)(?P<strike>.+?)(?<=\S)~~")
STYLES = {"both": ("bold", "italic"), "bold": ("bold",), "bold2": ("bold",), "italic": ("italic",),
          "italic2": ("italic",), "strike": ("strike",)}


def inline(text, styles=()):
    """Pieces of one line: bold, italic, code, links."""
    pieces, position = [], 0
    for found in INLINE.finditer(text):
        if found.start() > position:
            pieces.append((text[position:found.start()], styles))
        position = found.end()
        if found["escaped"]:
            pieces.append((found["escaped"], styles))
        elif found["code"]:
            pieces.append((found["code"].strip() or found["code"], (*styles, "mono")))
        elif found["address"] is not None:
            label, address = found["label"], found["address"]
            pieces += inline(label or address, (*styles, "link"))
            if label and address and label != address:
                pieces.append((f" ({address})", (*styles, "note")))
        else:
            name = next(name for name in STYLES if found[name] is not None)
            pieces += inline(found[name], (*styles, *STYLES[name]))
    if position < len(text):
        pieces.append((text[position:], styles))
    return pieces


def plain(text):
    return "".join(piece for piece, _styles in inline(text))


def table(lines, width):
    """A table as aligned lines of a monospace font, at most `width` characters wide.
    Long cells continue on the next line."""
    rows = []
    for line in lines:
        if TABLE_LINE.match(line):
            continue
        cells = re.split(r"(?<!\\)\|", line.strip().removeprefix("|").removesuffix("|"))
        rows.append([plain(re.sub(r"<br\s*/?>", " ", cell).strip()) for cell in cells])
    count = max(map(len, rows), default=0)
    rows = [row + [""] * (count - len(row)) for row in rows]
    widths = [max(1, *(len(row[n]) for row in rows)) for n in range(count)]
    while sum(widths) + 3 * (count - 1) > width and max(widths) > 5:
        widths[widths.index(max(widths))] -= 1
    pieces = []
    for number, row in enumerate(rows):
        cells = [textwrap.wrap(cell, size) or [""] for cell, size in zip(row, widths)]
        for line in range(max(map(len, cells))):
            words = [(cell[line] if line < len(cell) else "").ljust(size) for cell, size in zip(cells, widths)]
            pieces.append((" │ ".join(words).rstrip() + "\n", ("table", "bold") if number == 0 else ("table",)))
        if number == 0:
            pieces.append(("─┼─".join("─" * size for size in widths) + "\n", ("table",)))
    return pieces


class Renderer:
    """Renders a text that is still growing. feed() returns the pieces of the lines that
    are complete now; `rest` is the unfinished end, to be shown as plain text."""

    def __init__(self, width=60):
        self.width = width          # of a table, in characters
        self.line = ""              # the last line, not complete yet
        self.table = []             # lines of a table that may go on
        self.fence = None           # what ends the current code block
        self.gap = False            # there was an empty line before

    @property
    def rest(self):
        return "".join(line + "\n" for line in self.table) + self.line

    def feed(self, text):
        *lines, self.line = (self.line + text).split("\n")
        return [piece for line in lines for piece in self._line(line)]

    def finish(self):
        """The rest, as if the text ended here."""
        pieces = self.feed("\n") if self.line else []
        return pieces + self._end_table()

    def _end_table(self):
        lines, self.table = self.table, []
        if len(lines) > 1 and TABLE_LINE.match(lines[1]):
            return table(lines, self.width)
        return [piece for line in lines for piece in [*inline(line, ("text",)), ("\n", ("text",))]]

    def _line(self, line):
        fence = FENCE.match(line)
        if self.fence:
            if fence and fence[1].startswith(self.fence) and not fence[2].strip():
                self.fence = None
                return []
            return [(line + "\n", ("code",))]
        if line.lstrip().startswith("|"):
            self.table.append(line)
            return []
        return self._end_table() + self._simple_line(line, fence)

    def _simple_line(self, line, fence):
        gap, self.gap = self.gap, not line.strip()
        if self.gap:
            return []               # the styles have their own distance above
        if fence:
            self.fence = fence[1]
            return []
        if RULE.match(line):
            return [("─" * 20 + "\n", ("note",))]
        if found := HEADING.match(line):
            style, text = f"heading{min(len(found[1]), 3)}", found[2]
        elif found := ITEM.match(line):
            marker = found[2] if found[2][0].isdigit() else "•"
            style = ("item", min(len(found[1].expandtabs(4)) // 2, 4), marker + " ")
            text = found[3]
            return [(marker + " ", (style,)), *inline(text, (style,)), ("\n", (style,))]
        elif found := QUOTE.match(line):
            style, text = "quote", found[1]
        else:
            style, text = "paragraph" if gap else "text", line.strip()
        return [*inline(text, (style,)), ("\n", (style,))]


class SpokenText:
    """Sentences to read aloud from a text that is still growing. Code and tables are
    left out."""

    def __init__(self):
        self.rest = ""
        self.fence = None

    def feed(self, text):
        complete, self.rest = split_sentences(self.rest + text)
        return [sentence for part in complete if (sentence := self._clean(part))]

    def finish(self):
        return self.feed("\n")

    def _clean(self, sentence):
        fence = FENCE.match(sentence)
        if self.fence:
            if fence and fence[1].startswith(self.fence):
                self.fence = None
            return ""
        if fence:
            self.fence = fence[1]
            return ""
        if "|" in sentence or RULE.match(sentence):
            return ""
        for pattern, group in ((QUOTE, 1), (HEADING, 2), (ITEM, 3)):
            if (found := pattern.match(sentence)) and not (pattern is ITEM and found[2][0].isdigit()):
                sentence = found[group]
        return re.sub(r"\s*\(https?://[^)]*\)", "", plain(sentence)).strip()
