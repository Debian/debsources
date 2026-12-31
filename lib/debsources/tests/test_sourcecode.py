# Copyright (C) 2013-2027  The Debsources developers
# <qa-debsources@lists.alioth.debian.org>.
# See the AUTHORS file at the top-level directory of this distribution and at
# https://salsa.debian.org/qa/debsources/blob/master/AUTHORS
#
# This file is part of Debsources. Debsources is free software: you can
# redistribute it and/or modify it under the terms of the GNU Affero General
# Public License as published by the Free Software Foundation, either version 3
# of the License, or (at your option) any later version.  For more information
# see the COPYING file at the top-level directory of this distribution and the
# COPYING file for the GNU Affero General Public License.

import os
import tempfile
import unittest
from pathlib import Path

from debsources.app.sourcecode import MAX_HL_ITEMS, SourceCodeIterator


class SourceCodeIteratorHLTests(unittest.TestCase):
    """Tests for the parsing of the hl= line-highlight parameter.

    Regression tests for the DoS via unbounded expansion of hl ranges:
    https://bugs.debian.org/ (hl=a:b used to be expanded integer by
    integer into a set, letting one unauthenticated request force a
    worker to build an arbitrarily large set).
    """

    NB_LINES = 100

    def setUp(self):
        fd, self.tmpfile = tempfile.mkstemp(suffix=".c")
        os.close(fd)
        self.path = Path(self.tmpfile)
        with self.path.open("w") as f:
            for i in range(1, self.NB_LINES + 1):
                f.write("line %d\n" % i)

    def tearDown(self):
        os.unlink(self.tmpfile)

    def highlighted(self, hl):
        """return the set of line numbers that get highlighted"""
        iterator = SourceCodeIterator(self.path, hl=hl)
        return set(
            line_number
            for (line_number, (_, class_)) in enumerate(iterator, start=1)
            if class_
        )

    def test_single_line(self):
        self.assertEqual(self.highlighted("42"), set([42]))

    def test_small_range(self):
        self.assertEqual(self.highlighted("1:5"), set([1, 2, 3, 4, 5]))

    def test_mixed_and_spaces(self):
        self.assertEqual(self.highlighted("1, 3:5,9"), set([1, 3, 4, 5, 9]))

    def test_invalid_pieces_are_ignored(self):
        self.assertEqual(self.highlighted("foo,2:bar,1:2:3,7"), set([7]))

    def test_reversed_range_is_ignored(self):
        # range(5, 2) was empty in the original implementation
        self.assertEqual(self.highlighted("5:2"), set())

    def test_lines_outside_file_never_highlighted(self):
        self.assertEqual(
            self.highlighted("%d:%d" % (self.NB_LINES + 1, self.NB_LINES + 10)), set()
        )

    def test_huge_range_is_not_expanded(self):
        # the interval must be kept compact: no per-integer expansion,
        # memory/CPU cost must not depend on the range width
        hl = "1:2000000000"
        iterator = SourceCodeIterator(self.path, hl=hl)
        self.assertEqual(iterator.hls, [(1, 2000000000)])
        # and rendering is unchanged: only real lines get highlighted
        self.assertEqual(self.highlighted(hl), set(range(1, self.NB_LINES + 1)))

    def test_too_many_items_are_capped(self):
        hl = ",".join(str(i) for i in range(1, MAX_HL_ITEMS + 1000))
        iterator = SourceCodeIterator(self.path, hl=hl)
        self.assertEqual(len(iterator.hls), MAX_HL_ITEMS)

    def test_no_hl(self):
        self.assertEqual(self.highlighted(None), set())
        iterator = SourceCodeIterator(self.path)
        self.assertEqual(iterator.hls, [])

    def test_iteration_yields_lines_with_flag(self):
        iterator = SourceCodeIterator(self.path, hl="2")
        lines = list(iterator)
        self.assertEqual(len(lines), self.NB_LINES)
        self.assertEqual(lines[1], ("line 2\n", True))
        self.assertEqual(lines[0], ("line 1\n", False))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
