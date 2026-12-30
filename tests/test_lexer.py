"""Exercise the public lexer API using the default regex matcher."""

from contextlib import redirect_stdout
from io import StringIO
import unittest

import lex2


class LexerTests(unittest.TestCase):
  def setUp(self):
    self.word = lex2.Rule("WORD", r"[a-z]+")
    self.number = lex2.Rule("NUMBER", r"(\d+)(?:\.(\d+))?")
    self.lexer = lex2.make_lexer()([self.word, self.number])
    self.addCleanup(self.lexer.close)

  def test_captures_and_positions(self):
    self.lexer.load("abc 12.50 3")
    word = self.lexer.next_token()
    decimal = self.lexer.next_token()
    integer = self.lexer.next_token()

    self.assertEqual((word.id, word.data, word.pos.pos), ("WORD", "abc", 0))
    self.assertEqual((decimal.id, decimal.data, decimal.pos.col), ("NUMBER", "12.50", 4))
    self.assertEqual(decimal.groups, ("12", "50"))
    self.assertEqual(integer.groups, ("3", None))
    with self.assertRaises(lex2.excs.EOF):
      self.lexer.next_token()

  def test_ruleset_order_and_restoration(self):
    keyword = lex2.Rule("IF", r"if\b")
    self.lexer.load("if iff if")
    self.lexer.push_ruleset([keyword, self.word])
    self.assertEqual(self.lexer.next_token().id, "IF")
    self.assertEqual(self.lexer.next_token().data, "iff")
    self.lexer.pop_ruleset()
    self.assertEqual(self.lexer.next_token().id, "WORD")

  def test_comment_rules_and_return_overrides(self):
    comments = lex2.predefs.Comments()
    comments.add_singleline_comment("#").add_multiline_comment(r"/\*", r"\*/")
    self.lexer.push_ruleset([comments.rule(), self.word, self.number])
    self.lexer.load("/* skip */ before 42 # keep")
    self.assertEqual(self.lexer.next_token().data, "before")
    self.lexer.get_options().id_returns.update(NUMBER=False, COMMENT=True)
    self.assertEqual(self.lexer.next_token().data, "# keep")
    with self.assertRaises(lex2.excs.EOF):
      self.lexer.next_token()

  def test_ignored_space_is_handled_by_a_rule(self):
    self.lexer.push_ruleset([lex2.Rule("INDENT", r" +"), self.word])
    self.lexer.get_options().space.ignored = True
    self.lexer.load("  text")
    indent = self.lexer.next_token()
    self.assertEqual((indent.id, indent.data), ("INDENT", "  "))
    self.assertEqual(self.lexer.next_token().data, "text")

  def test_unknown_token_stops_at_whitespace(self):
    self.lexer.load("ok $bad next")
    self.lexer.next_token()
    with self.assertRaises(lex2.excs.UnknownTokenError) as caught:
      self.lexer.next_token()
    self.assertEqual(caught.exception.data, "$bad")
    self.assertEqual(caught.exception.pos.pos, 3)

  def test_token_validation(self):
    self.lexer.load("name")
    token = self.lexer.next_token()
    token.validate_rule(self.word)
    with self.assertRaises(lex2.excs.UnexpectedTokenError) as caught:
      token.validate_rule(self.number)
    self.assertEqual(caught.exception.received_id, "WORD")
    self.assertEqual(caught.exception.expected_ids, ["NUMBER"])
    self.assertEqual(caught.exception.data, "name")

  def test_validation_against_multiple_rules(self):
    self.lexer.load("name")
    token = self.lexer.next_token()
    token.validate_rule_oneof([self.number, self.word])
    with self.assertRaises(lex2.excs.UnexpectedTokenError) as caught:
      token.validate_rule_oneof([self.number, lex2.predefs.space])
    self.assertEqual(caught.exception.expected_ids, ["NUMBER", "SPACE"])
    self.assertEqual(caught.exception.received_id, "WORD")

  def test_peek_leaves_the_token_for_the_next_read(self):
    self.lexer.load("first second")
    self.assertEqual(self.lexer.peek_token().data, "first")
    self.assertEqual(self.lexer.peek_token().data, "first")
    self.assertEqual(self.lexer.next_token().data, "first")
    self.assertEqual(self.lexer.peek_token().data, "second")
    self.assertEqual(self.lexer.next_token().data, "second")
    with self.assertRaises(lex2.excs.EOF):
      self.lexer.peek_token()

  def test_replacing_input_discards_lookahead(self):
    self.lexer.load("old")
    self.lexer.peek_token()
    self.lexer.load("new")
    self.assertEqual(self.lexer.peek_token().data, "new")
    self.lexer.close()
    with self.assertRaises(RuntimeError):
      self.lexer.peek_token()

  def test_profiler_counts_consumed_tokens_only(self):
    make_profiler = lex2.make_lexer(LEXER_T=lex2.lexer.ProfilerLexer)
    comment = lex2.predefs.Comments().add_multiline_comment(r"/\*", r"\*/")
    lexer = make_profiler([comment.rule(), self.word])
    lexer.load("/* skip */ first second")
    with redirect_stdout(StringIO()) as report:
      lexer.peek_token()
      lexer.next_token()
      lexer.peek_token()
      lexer.close()
    self.assertIn("WORD : 1", report.getvalue().splitlines())
    self.assertNotIn("COMMENT", report.getvalue())

  def test_invalid_rules(self):
    with self.assertRaises(ValueError):
      lex2.Rule("EMPTY", "")
    with self.assertRaises(ValueError):
      lex2.predefs.Comments().rule()
    with self.assertRaises(TypeError):
      self.lexer.push_ruleset(["not a rule"])
