import re
import unittest

from py.copy_strongs import (
    copyStrongs,
    likeness,
    lineUp,
    normaliseStrongs,
    normaliseWord,
    oldWords,
    transferVerse,
)
from sword_to_json import (
    getTextAsXML,
    getWordArrayFromNodes,
    hasPsalmTitleAsHeading,
    withoutStrongs,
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


class PunctuationNumbers(unittest.TestCase):
    def test_punctuation_has_no_number(self):
        # From engNET2016eb Genesis 1:31, where "!" had "was".
        self.assertEqual(
            words(
                '<w lemma="strong:H2896">good</w><w lemma="strong:H1961">!</w> '
                '<w lemma="strong:H2009">There</w>'
            ),
            [['good', 'H2896'], ['!'], ['There', 'H2009']],
        )

    def test_any_punctuation_has_no_number(self):
        for mark in (':', '?', '–', '.”', ',', '،', '«'):
            with self.subTest(mark=mark):
                self.assertEqual(
                    words(f'<w lemma="strong:H6212" morph="x">{mark}</w>'),
                    [[mark]],
                )

    def test_words_with_punctuation_keep_their_number(self):
        self.assertEqual(
            words('<w lemma="strong:H1876">“Let</w>'),
            [['“Let', 'H1876']],
        )

    def test_myanmar_particles_keep_their_number(self):
        # From myajvb1840eb: these marks are words, "and" or "of".
        for mark in ('၍', '၌', '၏', '၊'):
            with self.subTest(mark=mark):
                self.assertEqual(
                    words(f'<w lemma="strong:G2532">{mark}</w>'),
                    [[mark, 'G2532']],
                )


class LeakedStrongsNumbers(unittest.TestCase):
    # engNET2016eb has numbers written as text after their word, left over
    # from the USFM it was made from: Lord|strong="H3069".

    def test_a_divine_name_gets_its_number(self):
        # From Leviticus 1:11.
        self.assertEqual(
            words(
                'before the <seg><divineName>Lord</divineName></seg>'
                '|strong="H3069"<w lemma="strong:H1121">, and the sons</w>'
            ),
            [
                ['before the'],
                ['Lord', 'dvnNm H3069'],
                [', and the sons', 'H1121'],
            ],
        )

    def test_text_after_a_divine_name_gets_its_number_too(self):
        # From Joshua 12:6, as for "’s" in a <w> with a divine name.
        self.assertEqual(
            words(
                'the <seg><divineName>Lord</divineName></seg>’s'
                '|strong="H3069" <w lemma="strong:H5650">servant</w>'
            ),
            [
                ['the'],
                ['Lord', 'dvnNm H3069'],
                ['’s', 'H3069'],
                ['servant', 'H5650'],
            ],
        )

    def test_a_word_gets_its_number(self):
        # From Genesis 3:11: the number is only for "said".
        self.assertEqual(
            words(
                'And the <seg><divineName>Lord</divineName></seg> God '
                'said|strong="H0559", <w lemma="strong:H4310">“Who</w>'
            ),
            [
                ['And the'],
                ['Lord', 'dvnNm'],
                ['God'],
                ['said', 'H559'],
                [','],
                ['“Who', 'H4310'],
            ],
        )

    def test_marked_text_gets_its_number(self):
        for markup, expected in (
            # From Matthew 21:9.
            ('<hi type="italic">Hosanna</hi>|strong="G5614"', 'Hosanna'),
            # From Luke 2:24.
            ('<seg type="otPassage">or</seg>|strong="G2228"', 'or'),
            # From Matthew 5:33.
            (
                '<seg type="otPassage"> <hi type="italic">Do not</hi></seg>'
                '|strong="G3756"',
                'Do not',
            ),
        ):
            with self.subTest(markup=markup):
                number = re.search(r'strong="(\w+)"', markup).group(1)
                self.assertEqual(words(markup), [[expected, number]])

    def test_text_after_marked_text_is_part_of_its_word(self):
        # From Joel 1:4.
        self.assertEqual(
            words('the <hi type="italic">‘arbeh</hi>-locust|strong="H1501"'),
            [['the'], ['‘arbeh-locust', 'H1501']],
        )

    def test_a_number_after_a_space_is_left_out(self):
        # From Psalm 89:3: no word says which one it belongs to.
        self.assertEqual(
            words(
                'The <seg><divineName>Lord</divineName></seg> said, '
                '|strong="H3772" <l level="1"/>'
            ),
            [['The'], ['Lord', 'dvnNm'], ['said,']],
        )

    def test_exodus_3_14(self):
        self.assertEqual(
            words(
                '<w lemma="strong:H4872">Moses</w>, “<seg><divineName>I am'
                '</divineName></seg>|strong="H1961" <w lemma="strong:H0834">'
                'that</w> <seg><divineName>I am</divineName></seg>.” And he '
                'said, “You must say this|strong="H3541" '
                '<w lemma="strong:H3478">to the Israelites</w>'
            ),
            [
                ['Moses', 'H4872'],
                [', “'],
                ['I am', 'dvnNm H1961'],
                ['that', 'H834'],
                ['I am', 'dvnNm'],
                ['.” And he said, “You must say'],
                ['this', 'H3541'],
                ['to the Israelites', 'H3478'],
            ],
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
        self.assertIs(hasPsalmTitleAsHeading('spapddpt2022eb', 3), True)
        # Psalm 1 has no title in Hebrew, so its heading is an addition,
        # unless it's translated from the Hebrew text (see below).
        self.assertEqual(hasPsalmTitleAsHeading('spapddpt2022eb', 1), 'tagged')

    def test_modules_that_mark_titles_as_headings(self):
        for module in ('JapKougo', 'NorthernAzeri', 'SpaRV1909'):
            with self.subTest(module=module):
                self.assertIs(hasPsalmTitleAsHeading(module, 3), True)

    def test_untitled_psalms_keep_a_heading_with_strongs_numbers(self):
        # SpaRV1909 Psalm 111:1: "Aleluya" is the Hebrew's first word, and
        # has its Strong's numbers, but is marked as a heading.
        markup = (
            '<title><w lemma="strong:H1984 strong:H3050">Aleluya</w>.</title> '
            '<w lemma="Strong:H3034">ALABARÉ</w>'
        )
        self.assertEqual(
            getWordArrayFromNodes('Psalms', getTextAsXML(markup, ''), [], 'tagged'),
            [['Aleluya', 'H1984 H3050'], ['.'], ['ALABARÉ', 'H3034']],
        )

    def test_untitled_psalms_leave_out_other_headings(self):
        self.assertEqual(self.words(keep_headings='tagged'), [['cómo se multiplicaron']])

    def test_other_modules_are_unaffected(self):
        self.assertFalse(hasPsalmTitleAsHeading('engbsb2020eb', 3))

    def test_modules_that_mark_one_title_wrongly(self):
        self.assertTrue(hasPsalmTitleAsHeading('ben2006eb', 17))
        self.assertFalse(hasPsalmTitleAsHeading('ben2006eb', 3))



class WithoutStrongs(unittest.TestCase):
    # For modules tagged by machine, whose numbers are wrong (--no-strongs).
    def test_numbers_are_removed(self):
        self.assertEqual(
            withoutStrongs([['In', 'H7225'], ['the beginning', 'H7225 H0'], ['God', 'H2050b']]),
            [['In'], ['the beginning'], ['God']],
        )

    def test_other_labels_are_kept(self):
        self.assertEqual(
            withoutStrongs([['Lord', 'dvnNm H3068'], ['and', 'added H430'], ['so', 'added']]),
            [['Lord', 'dvnNm'], ['and', 'added'], ['so', 'added']],
        )

    def test_grammar_is_kept(self):
        self.assertEqual(
            withoutStrongs([['created', 'H1254', 'TH8804'], ['λόγος', 'G3056', 'N-NSM']]),
            [['created', '', 'TH8804'], ['λόγος', '', 'N-NSM']],
        )

    def test_words_without_numbers_are_unchanged(self):
        self.assertEqual(withoutStrongs([['.'], ['word']]), [['.'], ['word']])
        self.assertEqual(withoutStrongs('plain text'), 'plain text')


class CopyStrongs(unittest.TestCase):
    """--strongs-from, ported from sync.bible's scripts/fix-ebible-strongs.js
    --from, with its tests."""

    def test_a_word_with_grammar_but_no_number_has_an_empty_label(self):
        # As the converter writes it, never null.
        old = oldWords([['God', 'H430']])
        self.assertEqual(
            transferVerse([['And', 'H1', 'CONJ'], ['God', 'H2', 'N']], old)['verse'],
            [['And', '', 'CONJ'], ['God', 'H430', 'N']],
        )

    def test_a_word_with_another_reading_but_no_number_has_an_empty_label(self):
        old = oldWords([['God', 'H430']])
        reading = [{'replaces': 1, 'words': [['At first']]}]
        self.assertEqual(
            transferVerse([['In the beginning', '', '', reading], ['God']], old)['verse'],
            [['In the beginning', '', '', reading], ['God', 'H430']],
        )

    def test_numbers_lose_leading_zeros(self):
        self.assertEqual(normaliseStrongs('H0430'), 'H430')
        self.assertEqual(normaliseStrongs('g25'), 'G25')
        self.assertIsNone(normaliseStrongs('dvnNm'))

    def test_words_are_compared_without_case_punctuation_or_a_possessive(self):
        self.assertEqual(normaliseWord('God’s'), 'god')
        self.assertEqual(normaliseWord('“Let'), 'let')
        self.assertEqual(normaliseWord(','), '')

    def test_words_are_lined_up_in_order(self):
        self.assertEqual(
            lineUp(['a', 'b', 'c', 'd'], ['a', 'x', 'c', 'd']),
            [[0, 0], [2, 2], [3, 3]],
        )
        self.assertEqual(likeness(['a', 'b'], ['a', 'b']), 1)
        self.assertEqual(likeness(['a', 'b'], ['c']), 0)

    def test_only_words_in_the_old_copy_are_tagged_with_its_phrases(self):
        old = oldWords([
            ['In the beginning', 'H7225'],
            ['God', 'H0430'],
            ['created', 'H1254'],
            ['the'],
            ['son, whom', 'H834'],
        ])
        verse = [
            ['In', 'H8064'], ['the', 'H1254'], ['beginning', 'H7225'], [','],
            ['God', 'H8064'], ['made', 'H1254'], ['the', 'H1254'], ['son'],
            [','], ['whom', 'H1'], ['Lord', 'dvnNm H3068'],
        ]
        self.assertEqual(transferVerse(verse, old)['verse'], [
            ['In the beginning', 'H7225'], [','], ['God', 'H430'], ['made'],
            ['the'], ['son, whom', 'H834'], ['Lord', 'dvnNm'],
        ])

    def test_verses_are_matched_nearby(self):
        bible = {'books': {'Genesis': [[
            [['first', 'H9']], [['God', 'H8064'], ['said', 'H1']], 'plain',
        ]]}}
        old = {'books': {'Genesis': [[
            [['God', 'H430'], ['said', 'H559']], [['something', 'H1']],
        ]]}}
        result = copyStrongs(bible, old)
        self.assertEqual(bible['books']['Genesis'][0], [
            [['first']], [['God', 'H430'], ['said', 'H559']], 'plain',
        ])
        self.assertEqual(result, {'matched': 2, 'words': 3, 'unmatchedVerses': 1})


if __name__ == '__main__':
    unittest.main()
