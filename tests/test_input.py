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

  def test_file_input_with_and_without_buffering(self):
    with TemporaryDirectory() as directory:
      path = Path(directory) / "words.txt"
      words = ["alpha", "beta", "gamma"] * 150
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
