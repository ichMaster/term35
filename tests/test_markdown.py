import unittest

from pocket_shell.markdown import Renderer, SpokenText, inline, plain, table


def render(text, step=None, **options):
    renderer, pieces = Renderer(**options), []
    step = step or len(text) or 1
    for start in range(0, len(text), step):
        pieces += renderer.feed(text[start:start + step])
    return pieces + renderer.finish()


class InlineTest(unittest.TestCase):
    def test_styles(self):
        self.assertEqual(inline("a **b *c*** `d*e*`"), [
            ("a ", ()), ("b ", ("bold",)), ("c", ("bold", "italic")), (" ", ()), ("d*e*", ("mono",))])
        self.assertEqual(inline("***x*** ~~y~~"), [("x", ("bold", "italic")), (" ", ()), ("y", ("strike",))])

    def test_signs_that_are_not_markdown_stay(self):
        for text in ("5 * 3 * 2", "snake_case_name", "a ** b", "`", "2*3", "[1]", "**"):
            self.assertEqual(plain(text), text)
        self.assertEqual(plain(r"\*not italic\*"), "*not italic*")

    def test_links(self):
        self.assertEqual(plain("[Sway](https://swaywm.org)"), "Sway (https://swaywm.org)")
        self.assertEqual(plain("[https://a.b](https://a.b)"), "https://a.b")


class RendererTest(unittest.TestCase):
    def test_lines(self):
        self.assertEqual(render("# Назва\n\nТекст\nдалі\n\nАбзац\n1. раз\n  - два\n> цитата\n---"), [
            ("Назва", ("heading1",)), ("\n", ("heading1",)),
            ("Текст", ("paragraph",)), ("\n", ("paragraph",)), ("далі", ("text",)), ("\n", ("text",)),
            ("Абзац", ("paragraph",)), ("\n", ("paragraph",)),
            ("1. ", (("item", 0, "1. "),)), ("раз", (("item", 0, "1. "),)), ("\n", (("item", 0, "1. "),)),
            ("• ", (("item", 1, "• "),)), ("два", (("item", 1, "• "),)), ("\n", (("item", 1, "• "),)),
            ("цитата", ("quote",)), ("\n", ("quote",)), ("─" * 20 + "\n", ("note",))])

    def test_code_is_not_changed(self):
        self.assertEqual(render("```python\n# not **a** heading\n\n  | x\n```\nafter"), [
            ("# not **a** heading\n", ("code",)), ("\n", ("code",)), ("  | x\n", ("code",)),
            ("after", ("text",)), ("\n", ("text",))])

    def test_a_longer_fence_can_hold_a_shorter_one(self):
        self.assertEqual(render("````\n```\n````"), [("```\n", ("code",))])

    def test_the_unfinished_line_is_kept_apart(self):
        renderer = Renderer()
        self.assertEqual(renderer.feed("**не"), [])
        self.assertEqual(renderer.rest, "**не")
        self.assertEqual(renderer.feed("** так\nдалі"), [("не", ("text", "bold")), (" так", ("text",)), ("\n", ("text",))])
        self.assertEqual(renderer.rest, "далі")

    def test_pieces_of_any_size_give_the_same_result(self):
        text = "## A\n\n* **b** c\n\n| x | y |\n|---|---|\n| 1 | 2 |\n\n```\ncode\n```\nend"
        for step in (1, 3, 7):
            self.assertEqual(render(text, step), render(text))

    def test_table(self):
        text = "".join(piece for piece, _ in render("| Ім'я | Вік |\n|:--|--:|\n| **Оля** | 5 |\n"))
        self.assertEqual(text, "Ім'я │ Вік\n─────┼────\nОля  │ 5\n")

    def test_a_table_waits_until_it_is_complete(self):
        renderer = Renderer()
        self.assertEqual(renderer.feed("| a |\n|---|\n| 1"), [])
        self.assertEqual(renderer.rest, "| a |\n|---|\n| 1")
        self.assertEqual(len(renderer.feed(" |\n\n")), 3)

    def test_a_wide_table_is_wrapped_to_the_screen(self):
        lines = table(["| Команда | Опис |", "|---|---|", "| ls | " + "довгий опис " * 10 + "|"], 40)
        self.assertGreater(len(lines), 4)
        self.assertLessEqual(max(len(line) for line, _ in lines), 41)

    def test_lines_with_bars_that_are_no_table(self):
        self.assertEqual("".join(piece for piece, _ in render("|x| = 5\nтак")), "|x| = 5\nтак\n")

    def test_empty(self):
        self.assertEqual(render(""), [])


class SpokenTextTest(unittest.TestCase):
    def test_code_and_tables_are_left_out(self):
        text = SpokenText()
        said = text.feed("## Диск\n\nКоманда **df** показує `місце`. Ось вона:\n```sh\ndf -h. echo 1\n```\n"
                         "- перший [сайт](https://a.b)\n| a. b | c |\n|---|---|\nКі")
        self.assertEqual(said, ["Диск", "Команда df показує місце.", "Ось вона:", "перший сайт"])
        self.assertEqual(text.feed("нець") + text.finish(), ["Кінець"])


if __name__ == "__main__":
    unittest.main()
