import re
import unittest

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


class EmptyWords(unittest.TestCase):
    """Byz leaves some words' text and number outside an empty <w>."""

    def test_text_and_number_before_an_empty_word(self):
        for markup, expected in (
            # From Byz Matthew 2:11.
            ('ειδον 3708<w lemma="strong:G5627 strong:G" morph="robinson:V-2AAI-3P"></w>',
             ['ειδον', 'G3708', 'TG5627 V-2AAI-3P']),
            ('ανοιξαντες 455<w lemma="strong:G strong:G5660" morph="robinson:V-AAP-NPM"></w>',
             ['ανοιξαντες', 'G455', 'TG5660 V-AAP-NPM']),
        ):
            with self.subTest(markup=markup):
                self.assertEqual(words(markup), [expected])

    def test_a_second_parsing_of_a_word_is_left_out(self):
        # From Byz Matthew 4:15: γη could be nominative or vocative.
        self.assertEqual(
            words('<w lemma="strong:G1093" morph="robinson:N-NSF">γη</w> <w lemma="strong:G1093" morph="robinson:N-VSF"></w> <w lemma="strong:G2194" morph="robinson:N-PRI">ζαβουλων</w>'),
            [['γη', 'G1093', 'N-NSF'], ['ζαβουλων', 'G2194', 'N-PRI']],
        )

    def test_text_before_an_empty_word_is_left_untagged(self):
        # From ChiUn Genesis 1:30, where 至於 isn't H3605 "all", and Byz
        # Matthew 2:11: there's no telling them apart.
        for markup, expected in (
            ('至於<w lemma="strong:H09001 strong:H03605"></w> <w lemma="strong:H0776">地上</w>',
             [['至於'], ['地上', 'H776']]),
            ('προσεκυνησαν <w lemma="strong:G4352 strong:G5656" morph="robinson:V-AAI-3P"></w>',
             [['προσεκυνησαν']]),
        ):
            with self.subTest(markup=markup):
                self.assertEqual(words(markup), expected)

    def test_an_untranslated_word_is_left_out(self):
        # From ChiUn Genesis 8:21: the comma isn't the word for H3068.
        self.assertEqual(
            words('<w lemma="strong:H07381">之氣</w>，<w lemma="strong:H03068"></w> <w lemma="strong:H0413 strong:H03820">就心裡</w>'),
            [['之氣', 'H7381'], ['，'], ['就心裡', 'H413 H3820']],
        )
        # From ChiUn Genesis 1:2, where 面 is after 淵's word.
        self.assertEqual(
            words('<w lemma="strong:H08415">淵</w>面<w lemma="strong:H05921 strong:H06440"></w>'),
            [['淵', 'H8415'], ['面']],
        )

    def test_a_word_after_a_tag(self):
        # From Byz Revelation 14:1 and 3:19, in other readings.
        for markup, expected in (
            ('<seg subType="x-1" type="x-variant">ρμδ 1540<w lemma="strong:G5062 strong:G5064" morph="robinson:A-NUI-ABB"></w> </seg>',
             ['ρμδ', 'G1540 G5062 G5064', 'A-NUI-ABB']),
            ('<seg subType="x-1" type="x-variant">ζηλευε 0<w lemma="strong:G2206 strong:G5720" morph="robinson:V-PAM-2S"></w> </seg>',
             ['ζηλευε', 'G2206', 'TG5720 V-PAM-2S']),
        ):
            with self.subTest(markup=markup):
                self.assertEqual(words(markup), [expected])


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


if __name__ == '__main__':
    unittest.main()
