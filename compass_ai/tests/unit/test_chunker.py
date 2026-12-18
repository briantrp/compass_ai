from __future__ import annotations

import unittest

from compass_ai.rag.chunker import chunk_text


class TestChunker(unittest.TestCase):
	def test_short_text_is_one_chunk(self):
		self.assertEqual(chunk_text("  hello  ", size=10, overlap=2), ["hello"])

	def test_size_overlap_and_word_boundary(self):
		text = "aaaa bbbb cccc dddd eeee"
		chunks = chunk_text(text, size=10, overlap=5)
		self.assertTrue(all(len(c) <= 10 for c in chunks))
		self.assertTrue(all(not c.startswith(" ") for c in chunks))
		self.assertGreater(len(chunks), 2)
		self.assertIn("bbbb", chunks[1])  # overlap carries the tail forward
		self.assertTrue(set(text.split()) <= {w for c in chunks for w in c.split()})

	def test_hard_cut_without_whitespace(self):
		chunks = chunk_text("x" * 25, size=10, overlap=0)
		self.assertEqual([len(c) for c in chunks], [10, 10, 5])

	def test_invalid_parameters(self):
		for size, overlap in ((0, 0), (5, -1), (5, 5), (5, 6)):
			with self.assertRaises(ValueError):
				chunk_text("abc", size=size, overlap=overlap)

	def test_empty_text(self):
		self.assertEqual(chunk_text("   \n ", size=5, overlap=1), [])
