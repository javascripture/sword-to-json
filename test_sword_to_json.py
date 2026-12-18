import unittest

from sword_to_json import (
    getTextAsXML,
    getWordArrayFromNodes,
    hasPsalmTitleAsHeading,
    tidyWords,
)


def words(markup):
    return getWordArrayFromNodes('Genesis', getTextAsXML(markup, ''), [])


class StrongsNumbers(unittest.TestCase):
    def test_leading_zeros_are_removed(self):
        for lemma, expected in (
            ('H0776', 'H776'),
            ('H00776', 'H776'),
            ('H04872', 'H4872'),
            ('H3068', 'H3068'),
            ('G25', 'G25'),
            ('G01161', 'G1161'),
        ):
            with self.subTest(lemma=lemma):
                self.assertEqual(
                    words(f'<w lemma="strong:{lemma}">word</w>'),
                    [['word', expected]],
                )

    def test_every_number_of_a_word_loses_its_zeros(self):
        self.assertEqual(
            words('<w lemma="strong:G436 strong:G01161">Resist</w>'),
            [['Resist', 'G436 G1161']],
        )

    def test_numbers_joined_by_a_comma_are_separated(self):
        for lemma, expected in (
            # From francl2022eb 1 Timothy 5:18.
            ('strong:G3588,G0846', 'G3588 G846'),
            # With a space too, as in hlt2018eb Judges 1:14.
            ('strong:H5496, H9999', 'H5496 H9999'),
            ('strong:H01004, strong:H0001', 'H1004 H1'),
        ):
            with self.subTest(lemma=lemma):
                self.assertEqual(
                    words(f'<w lemma="{lemma}">word</w>'),
                    [['word', expected]],
                )

    def test_numbers_joined_by_a_plus_are_separated(self):
        for lemma, expected in (
            # From myajvb1840eb 1 Kings 15:7 and Genesis 41:11.
            ('strong:H5612+1697', 'H5612 H1697'),
            ('strong:H589+9999+1931', 'H589 H9999 H1931'),
        ):
            with self.subTest(lemma=lemma):
                self.assertEqual(
                    words(f'<w lemma="{lemma}">word</w>'),
                    [['word', expected]],
                )

    def test_numbers_run_together_are_separated(self):
        for lemma, expected in (
            # From myajvb1840eb Revelation 22:5.
            ('strong:G1519G3588, strong:G165', 'G1519 G3588 G165'),
            ('strong:H0430H03068', 'H430 H3068'),
            # Extended numbers keep their letter.
            ('strong:H2050bH376', 'H2050b H376'),
        ):
            with self.subTest(lemma=lemma):
                self.assertEqual(
                    words(f'<w lemma="{lemma}">word</w>'),
                    [['word', expected]],
                )

    def test_a_letter_with_no_number_is_left_out(self):
        # From myajvb1840eb Ezekiel 4:10.
        self.assertEqual(
            words('<w lemma="strong:H5704, strong:H">word</w>'),
            [['word', 'H5704']],
        )
        self.assertEqual(words('<w lemma="strong:H">word</w>'), [['word']])

    def test_a_number_without_a_letter_takes_the_one_before(self):
        for lemma, expected in (
            # From GerSch Genesis 1:23 and Matthew 14:21.
            ('strong:H2549 strong:3117', 'H2549 H3117'),
            ('strong:G4000 strong:435', 'G4000 G435'),
            ('strong:H02568 strong:03967', 'H2568 H3967'),
            # Only a letter from the same word.
            ('strong:3117', '3117'),
        ):
            with self.subTest(lemma=lemma):
                self.assertEqual(
                    words(f'<w lemma="{lemma}">word</w>'),
                    [['word', expected]],
                )

    def test_grammar_codes_go_with_the_grammar(self):
        # Strong's dictionaries end at H8674 and G5624: higher numbers are
        # codes for the grammar, which the KJV keeps in the third field.
        for markup, expected in (
            # From DutSVVA Genesis 1:1.
            ('<w lemma="strong:H1254 strong:H8804">schiep</w>',
             ['schiep', 'H1254', 'TH8804']),
            # They go before the word's other grammar.
            ('<w lemma="strong:G1080 strong:G5656" morph="robinson:V-AAI">生</w>',
             ['生', 'G1080', 'TG5656 V-AAI']),
            # A word with only a code, as in ChiUn.
            ('<w lemma="strong:H8799">了</w>', ['了', '', 'TH8799']),
            # From GerSch Genesis 41:34, where the code has no letter.
            ('<w lemma="strong:H2567 strong:8765">fünften</w>',
             ['fünften', 'H2567', 'TH8765']),
            ('<w lemma="strong:H2568 strong:H3027 strong:H7235 strong:H8799">fünfmal</w>',
             ['fünfmal', 'H2568 H3027 H7235', 'TH8799']),
            # The last numbers in the dictionaries, and ChiUn's prefixes.
            ('<w lemma="strong:H8674 strong:G5624">word</w>',
             ['word', 'H8674 G5624']),
            ('<w lemma="strong:H9002 strong:H7225">起初</w>',
             ['起初', 'H9002 H7225']),
        ):
            with self.subTest(markup=markup):
                self.assertEqual(words(markup), [expected])

    def test_grammar_codes_in_foreign_text_are_kept(self):
        self.assertEqual(
            words('<foreign><w lemma="strong:G2036 strong:G5627">said</w></foreign>'),
            [['said', 'G2036', 'TG5627']],
        )

    def test_the_prefix_can_have_a_capital(self):
        # From SpaRV1909 Genesis 1:1.
        self.assertEqual(
            words(
                '<w lemma="Strong:H7225">En el principio</w> '
                '<w lemma="Strong:H0430">Dios</w>'
            ),
            [['En el principio', 'H7225'], ['Dios', 'H430']],
        )

    def test_a_word_with_no_number_keeps_its_zero(self):
        # From ChiUn Genesis 2:9.
        self.assertEqual(
            words('<w lemma="strong:H06779 strong:H0">使</w>'),
            [['使', 'H6779 H0']],
        )

    def test_zeros_inside_and_at_the_end_are_kept(self):
        self.assertEqual(
            words('<w lemma="strong:H0430 strong:H02009">word</w>'),
            [['word', 'H430 H2009']],
        )

    def test_numbers_in_a_divine_name_are_separate(self):
        self.assertEqual(
            words(
                '<divineName>I <w lemma="strong:H01961">am</w> who I '
                '<w lemma="strong:H01961">am</w></divineName>'
            ),
            [['I am who I am', 'dvnNm H1961 H1961']],
        )

    def test_numbers_in_foreign_text_are_separate(self):
        self.assertEqual(
            words(
                '<foreign><w lemma="strong:H01902">Higgaion</w>. '
                '<w lemma="strong:H05542">Selah</w></foreign>'
            ),
            [['Higgaion. Selah', 'H1902 H5542']],
        )

    def test_a_divine_name_keeps_its_number(self):
        self.assertEqual(
            words('<w lemma="strong:H03068"><divineName>Lord</divineName>’s</w>'),
            [['Lord', 'dvnNm H3068'], ['’s', 'H3068']],
        )

    def test_punctuation_stays_with_an_unpadded_divine_name(self):
        # From WEB Numbers 3:41.
        self.assertEqual(
            tidyWords(words(
                '<w lemma="strong:H3068">Yahweh</w>—'
                '<w lemma="strong:H8478">instead</w>'
            )),
            [['Yahweh—', 'H3068'], ['instead', 'H8478']],
        )


class PsalmTitles(unittest.TestCase):
    # From spapddpt2022eb, Psalm 3:1.
    markup = (
        '<title canonical="false" type="sub">Salmo de David</title>'
        '<title type="parallel">(2 Samuel 15:13)</title>'
        'cómo se multiplicaron'
    )

    def words(self, **options):
        nodes = getTextAsXML(self.markup, '')
        return getWordArrayFromNodes('Psalms', nodes, [], **options)

    def test_headings_are_left_out(self):
        self.assertEqual(self.words(), [['cómo se multiplicaron']])

    def test_titles_marked_as_headings_can_be_kept(self):
        self.assertEqual(
            self.words(keep_headings=True),
            [['Salmo de David'], ['cómo se multiplicaron']],
        )

    def test_titles_marked_as_parallel_passages_can_be_kept(self):
        # As in xtn2016eb, where the other title is an added heading.
        self.assertEqual(
            self.words(keep_headings='parallel'),
            [['(2 Samuel 15:13)'], ['cómo se multiplicaron']],
        )
        self.assertEqual(hasPsalmTitleAsHeading('xtn2016eb', 3), 'parallel')

    def test_only_psalms_with_a_title_keep_it(self):
        self.assertTrue(hasPsalmTitleAsHeading('spapddpt2022eb', 3))
        # Psalm 1 has no title in Hebrew, so its heading is an addition.
        self.assertFalse(hasPsalmTitleAsHeading('spapddpt2022eb', 1))

    def test_other_modules_are_unaffected(self):
        self.assertFalse(hasPsalmTitleAsHeading('engbsb2020eb', 3))

    def test_modules_that_mark_one_title_wrongly(self):
        self.assertTrue(hasPsalmTitleAsHeading('ben2006eb', 17))
        self.assertFalse(hasPsalmTitleAsHeading('ben2006eb', 3))


if __name__ == '__main__':
    unittest.main()
