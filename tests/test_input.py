"""Test string and file input through the lexer."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import lex2


class InputTests(unittest.TestCase):
  def setUp(self):
    self.lexer = lex2.make_lexer()([lex2.Rule("WORD", r"\w+")])
    self.addCleanup(self.lexer.close)

  def test_closed_input(self):
    with self.assertRaises(RuntimeError):
      self.lexer.next_token()
    self.lexer.load("word")
    self.lexer.close()
    self.lexer.close()
    with self.assertRaises(RuntimeError):
      self.lexer.next_token()

  def test_unicode_offsets_count_characters(self):
    self.lexer.load("café 猫")
    self.assertEqual(self.lexer.next_token().data, "café")
    token = self.lexer.next_token()
    self.assertEqual((token.data, token.pos.pos, token.pos.col), ("猫", 5, 5))

  def test_tabs_are_skipped_or_returned_as_one_separator(self):
    self.lexer.load("a\t\tb")
    self.assertEqual(self.lexer.next_token().data, "a")
    self.assertEqual(self.lexer.next_token().data, "b")

    self.lexer.get_options().tab.returns = True
    self.lexer.load("\t\tend")
    tabs = self.lexer.next_token()
    self.assertEqual((tabs.id, tabs.data), ("TAB", "\t\t"))
    self.assertEqual(self.lexer.next_token().pos.col, 2)

  def test_line_endings_reset_the_column(self):
    self.lexer.get_options().newline.returns = True
    for convert, offset in ((False, 3), (True, 2)):
      with self.subTest(convert=convert):
        self.lexer.load("a\r\nb\nc", convert_line_endings=convert)
        self.lexer.next_token()
        newline = self.lexer.next_token()
        self.assertEqual((newline.id, newline.data), ("NEWLINE", "\n"))
        second = self.lexer.next_token().pos
        self.assertEqual((second.pos, second.ln, second.col), (offset, 1, 0))
        self.lexer.next_token()
        third = self.lexer.next_token().pos
        self.assertEqual((third.pos, third.ln, third.col), (offset + 2, 2, 0))

  def test_position_after_a_multiline_comment(self):
    comment = lex2.predefs.Comments().add_multiline_comment(r"/\*", r"\*/")
    self.lexer.push_ruleset([comment.rule(), lex2.Rule("WORD", r"\w+")])
    text = "/* first\nsecond\nend */  word"
    self.lexer.load(text)
    token = self.lexer.next_token()
    self.assertEqual(token.data, "word")
    self.assertEqual((token.pos.pos, token.pos.ln, token.pos.col), (text.index("word"), 2, 8))

  def test_file_input_with_and_without_buffering(self):
    with TemporaryDirectory() as directory:
      path = Path(directory) / "words.txt"
      # The first refill of a 1000-byte buffer ends inside the first 猫.
      words = ["x"] * 750 + ["猫", "café"] * 150
      path.write_text(" ".join(words), encoding="utf-8")
      for size in (0, 1):
        with self.subTest(buffer_size=size):
          self.lexer.open(path, buffer_size=size)
          try:
            self.assertEqual([self.lexer.next_token().data for _ in words], words)
            with self.assertRaises(lex2.excs.EOF):
              self.lexer.next_token()
          finally:
            self.lexer.close()

  def test_invalid_file_input(self):
    with TemporaryDirectory() as directory:
      path = Path(directory) / "missing.txt"
      with self.assertRaises(FileNotFoundError):
        self.lexer.open(path)
      path.touch()
      with self.assertRaises(ValueError):
        self.lexer.open(path, buffer_size=-1)

  def test_empty_string_signals_eof(self):
    self.lexer.load("")
    with self.assertRaises(lex2.excs.EOF):
      self.lexer.next_token()

  def test_unknown_token_at_end_of_input(self):
    self.lexer.load("word @")
    self.lexer.next_token()
    with self.assertRaises(lex2.excs.UnknownTokenError) as caught:
      self.lexer.next_token()
    self.assertEqual(caught.exception.data, "@")
    self.assertEqual(caught.exception.pos.pos, 5)

  def test_empty_file_signals_eof(self):
    with TemporaryDirectory() as directory:
      path = Path(directory) / "empty.txt"
      path.touch()
      for size in (0, 1):
        with self.subTest(buffer_size=size):
          self.lexer.open(path, buffer_size=size)
          try:
            with self.assertRaises(lex2.excs.EOF):
              self.lexer.next_token()
          finally:
            self.lexer.close()
