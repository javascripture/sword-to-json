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
    splitPiledUpVerses,
    useKnownVersification,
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
        # From ChiUn Genesis 1:30, where 至於 isn't H3605 "all".
        self.assertEqual(
            words('至於<w lemma="strong:H09001 strong:H03605"></w> <w lemma="strong:H0776">地上</w>'),
            [['至於'], ['地上', 'H776']],
        )

    def test_a_greek_word_before_an_empty_word_takes_its_number(self):
        # The empty word has Greek grammar, so the word before is its text.
        for markup, expected in (
            # From Byz Matthew 2:11.
            ('προσεκυνησαν <w lemma="strong:G4352 strong:G5656" morph="robinson:V-AAI-3P"></w>',
             [['προσεκυνησαν', 'G4352', 'TG5656 V-AAI-3P']]),
            # From TR Mark 1:9.
            ('<w lemma="strong:G2250" morph="robinson:N-DPF">ημεραις</w> ηλθεν <w lemma="strong:G2064" morph="robinson:V-2AAI-3S"></w> <w lemma="strong:G2424" morph="robinson:N-NSM">ιησους</w>',
             [['ημεραις', 'G2250', 'N-DPF'], ['ηλθεν', 'G2064', 'V-2AAI-3S'], ['ιησους', 'G2424', 'N-NSM']]),
            # Only the last of the text's words.
            ('του μαιναν <w lemma="strong:G3104" morph="robinson:N-PRI"></w>',
             [['του'], ['μαιναν', 'G3104', 'N-PRI']]),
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


class VerseMarkers(unittest.TestCase):
    """Some modules mark where another edition's verse starts, as text
    between the words: "(15:6)" in TR Matthew 15:6."""

    def test_a_marker_between_words_is_left_out(self):
        self.assertEqual(
            tidyWords(words('<w lemma="strong:G846">αυτου</w> (15:6) <w lemma="strong:G2532">και</w>')),
            [['αυτου', 'G846'], ['και', 'G2532']],
        )

    def test_a_marker_at_the_start_is_left_out(self):
        # TR Revelation 13:1.
        self.assertEqual(
            tidyWords(words('(12:18) <w lemma="strong:G2532">και</w>')),
            [['και', 'G2532']],
        )

    def test_a_marker_in_a_reading_is_left_out(self):
        # TR Matthew 23:13.
        self.assertEqual(
            tidyWords(words('<seg subType="x-1" type="x-variant">(23:14) <w lemma="strong:G3759">ουαι</w> </seg>')),
            [['ουαι', 'G3759']],
        )

    def test_a_reference_in_the_text_is_kept(self):
        # A verse that is all text is one text node: only a marker on its
        # own is left out.
        self.assertEqual(
            tidyWords(words('as it is written (3:16) here')),
            [['as it is written (3:16) here']],
        )


class TextInAngleBrackets(unittest.TestCase):
    """Some modules use < and > as text. Only GBF codes, which are two
    letters and nothing else (<FI>, <Fi>), are formatting to leave out."""

    def test_a_title_in_double_angle_brackets_is_kept(self):
        # JUB Psalm 4:1.
        self.assertEqual(
            tidyWords(words('<<To the Overcomer in Neginoth, A Psalm of David.>> Hear me when I call')),
            [['<<To the Overcomer in Neginoth, A Psalm of David.>> Hear me when I call']],
        )

    def test_gbf_codes_are_left_out(self):
        # YLT Genesis 1:2.
        self.assertEqual(
            tidyWords(words('and darkness <FI>is<Fi> on the face of the deep')),
            [['and darkness is on the face of the deep']],
        )

    def test_gbf_strongs_codes_with_a_number_are_left_out(self):
        # RusVZh Colossians 1:1.
        [[text]] = tidyWords(words('Павел<WG 3972>, <WG 1223> волею<WG 2307> Божиею'))
        self.assertEqual(text.split(), ['Павел,', 'волею', 'Божиею'])


class AcrosticLetters(unittest.TestCase):
    """DutSVVA heads each part of an acrostic psalm with its Hebrew letter,
    followed by a full stop that isn't in the heading. The letter is left
    out, as a heading, so its full stop goes too."""

    def converted(self, markup):
        return tidyWords(getWordArrayFromNodes('Psalms', getTextAsXML(markup, ''), []))

    def test_the_stop_after_a_letter_goes_with_it(self):
        # DutSVVA Psalm 25:2.
        self.assertEqual(
            self.converted('<title type="acrostic">Beth</title>. Mijn <w lemma="strong:H430">God</w>!'),
            self.converted('Mijn <w lemma="strong:H430">God</w>!'),
        )

    def test_a_letter_after_the_title(self):
        # DutSVVA Psalm 25:1.
        # The app shows a full stop on its own straight after the word before.
        self.assertEqual(
            self.converted('van <w lemma="strong:H1732">David</w>. <title type="acrostic">Aleph</title>. Tot U'),
            [['van'], ['David', 'H1732'], ['.'], ['Tot U']],
        )

    def test_other_text_after_a_letter_is_kept(self):
        self.assertEqual(
            self.converted('<title type="acrostic">Beth</title> Mijn God'),
            self.converted('Mijn God'),
        )


class RejoinedContractions(unittest.TestCase):
    """deu1912eb tags only the ending of some contracted words with the
    word's number: Mose'<w lemma="strong:H4872">s</w>. The ending is
    rejoined to its word, and keeps its number."""

    def converted(self, markup):
        return tidyWords(getWordArrayFromNodes('Exodus', getTextAsXML(markup, ''), []))

    def test_an_untagged_word_takes_its_tagged_ending(self):
        # deu1912eb Exodus 18:1.
        self.assertEqual(
            self.converted("Mose'<w lemma=\"strong:H4872\">s</w> <w lemma=\"strong:H2859\">Schwiegervater</w>"),
            [["Mose's", 'H4872'], ['Schwiegervater', 'H2859']],
        )

    def test_only_the_last_untagged_word_takes_the_number(self):
        # deu1912eb Genesis 3:3.
        self.assertEqual(
            self.converted("<w lemma=\"strong:H398\">Eßt</w> nicht davon, rührt'<w lemma=\"strong:H5060\">s</w> auch nicht"),
            [['Eßt', 'H398'], ['nicht davon,'], ["rührt's", 'H5060'], ['auch nicht']],
        )

    def test_a_tagged_word_keeps_its_own_number(self):
        self.assertEqual(
            self.converted("<w lemma=\"strong:H1\">couldn’</w><w lemma=\"strong:H2\">t</w>"),
            [['couldn’t', 'H1']],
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
        for module in (
            'JapKougo', 'NorthernAzeri', 'SpaRV1909',
            # Found when converting every Bible again for sync.bible.
            'BBE', 'Dari', 'agu2011eb', 'aii2014eb', 'bru2015eb',
            'cmnNCVt2010eb', 'hui2002eb', 'ifa2014eb', 'ifk2004eb',
            'nch2005eb', 'nhe2005eb', 'nhw2005eb', 'nop2005eb', 'som2008eb',
            'thaKJV2003eb', 'udu2005eb',
        ):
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
        # polubg2018eb marks the first half of five titles as headings.
        for psalm in (18, 52, 54, 59, 88):
            with self.subTest(psalm=psalm):
                self.assertTrue(hasPsalmTitleAsHeading('polubg2018eb', psalm))
        self.assertFalse(hasPsalmTitleAsHeading('polubg2018eb', 3))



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

    def test_numbers_are_removed_from_other_readings(self):
        self.assertEqual(
            withoutStrongs([['αχας', 'G881', 'N-PRI', [{'replaces': 1, 'words': [['αχαζ', 'G881', 'N-PRI'], ['δε', 'G1161']]}]]]),
            [['αχας', '', 'N-PRI', [{'replaces': 1, 'words': [['αχαζ', '', 'N-PRI'], ['δε']]}]]],
        )

    def test_a_reading_on_a_word_without_numbers_is_kept(self):
        self.assertEqual(
            withoutStrongs([['qui', '', '', [{'replaces': 3, 'words': [['beatus vir qui', 'H1']]}]]]),
            [['qui', '', '', [{'replaces': 3, 'words': [['beatus vir qui']]}]]],
        )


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


def x1(markup):
    return f'<seg subType="x-1" type="x-variant">{markup}</seg>'


def x2(markup):
    return f'<seg subType="x-2" type="x-variant">{markup}</seg>'


class VariantReadings(unittest.TestCase):
    """SWORD marks a module's main reading x-1, and another reading x-2. The
    other reading goes in a fourth item of the main reading's last word:
    {"replaces": how many words, ending with this one, it's instead of,
    "words": its words}. 0 means it's an addition after this word."""

    def test_a_word_with_another_reading(self):
        # WHNU Matthew 1:9.
        markup = (
            '<w lemma="strong:G3588" morph="robinson:T-ASM">τον</w> '
            + x1('<w lemma="strong:G881" morph="robinson:N-PRI">αχας</w> ')
            + x2('<w lemma="strong:G881" morph="robinson:N-PRI">αχαζ</w> ')
            + '<w lemma="strong:G1161" morph="robinson:CONJ">δε</w>'
        )
        self.assertEqual(
            tidyWords(words(markup)),
            [
                ['τον', 'G3588', 'T-ASM'],
                ['αχας', 'G881', 'N-PRI', [{'replaces': 1, 'words': [['αχαζ', 'G881', 'N-PRI']]}]],
                ['δε', 'G1161', 'CONJ'],
            ],
        )

    def test_a_reading_of_several_words(self):
        # Vulgate Psalm 1:1: the Gallican Psalter, then Jerome's from the
        # Hebrew, with a note that is left out like any other.
        markup = (
            x1('beatus vir <transChange type="added">et</transChange> qui ')
            + ' '
            + x2('<note placement="foot">Hebrew translation from Jerom</note>beatus vir qui ')
        )
        self.assertEqual(
            tidyWords(words(markup)),
            [
                ['beatus vir'],
                ['et', 'added'],
                ['qui', '', '', [{'replaces': 3, 'words': [['beatus vir qui']]}]],
            ],
        )

    def test_an_addition(self):
        # CzeCEP Luke 4:4 has another reading with no main reading.
        markup = 'jenom chlebem' + x2(', ale každým slovem Božím') + '.“'
        self.assertEqual(
            tidyWords(words(markup)),
            [
                ['jenom chlebem', '', '', [{'replaces': 0, 'words': [[', ale každým slovem Božím']]}]],
                ['.“'],
            ],
        )

    def test_punctuation_joined_to_the_last_word_keeps_the_reading(self):
        # A dash after a word is joined to it.
        markup = x1('<w lemma="strong:G2424">Ἰησοῦ</w>') + x2('<w lemma="strong:G5547">Χριστοῦ</w>') + '—and'
        self.assertEqual(
            tidyWords(words(markup)),
            [['Ἰησοῦ—', 'G2424', '', [{'replaces': 1, 'words': [['Χριστοῦ', 'G5547']]}]], ['and']],
        )

    def test_punctuation_on_its_own_can_be_the_reading(self):
        # The main reading is a dash joined to the word before.
        markup = '<w lemma="strong:G1">a</w>' + x1('—') + x2('<w lemma="strong:G2">b</w>') + ' c'
        self.assertEqual(
            tidyWords(words(markup)),
            [['a—', 'G1', '', [{'replaces': 1, 'words': [['b', 'G2']]}]], ['c']],
        )

    def test_two_readings_in_a_verse(self):
        markup = (
            x1('<w lemma="strong:G1">a</w> ') + x2('<w lemma="strong:G2">b</w> ')
            + '<w lemma="strong:G3">c</w> '
            + x1('<w lemma="strong:G4">d</w> <w lemma="strong:G5">e</w> ') + x2('<w lemma="strong:G6">f</w> ')
        )
        self.assertEqual(
            tidyWords(words(markup)),
            [
                ['a', 'G1', '', [{'replaces': 1, 'words': [['b', 'G2']]}]],
                ['c', 'G3'],
                ['d', 'G4'],
                ['e', 'G5', '', [{'replaces': 2, 'words': [['f', 'G6']]}]],
            ],
        )

    def test_a_reading_that_leaves_words_out(self):
        # WHNU Matthew 6:8: the other reading has no "ὁ θεὸς".
        markup = (
            x1('[<w lemma="strong:G3588">ο</w> <w lemma="strong:G2316">θεος</w>] ')
            + x2(' ') + '<w lemma="strong:G3962">πατηρ</w>'
        )
        self.assertEqual(
            tidyWords(words(markup)),
            [
                ['[ο', 'G3588'],
                ['θεος', 'G2316'],
                # The bracket is part of the main reading too.
                [']', '', '', [{'replaces': 3, 'words': []}]],
                ['πατηρ', 'G3962'],
            ],
        )

    def test_an_empty_addition_is_left_out(self):
        self.assertEqual(
            tidyWords(words('<w lemma="strong:G1">a</w>' + x2(' '))),
            [['a', 'G1']],
        )

    def test_a_verse_with_only_another_reading(self):
        # LXX Susanna 1:1 is only in Theodotion's text, the other reading.
        self.assertEqual(
            tidyWords(words(x2('<w lemma="strong:G2532">καὶ</w> ἦν'))),
            [['', '', '', [{'replaces': 0, 'words': [['καὶ', 'G2532'], ['ἦν']]}]]],
        )

    def test_a_reading_before_the_first_word(self):
        self.assertEqual(
            tidyWords(words(x2('<w lemma="strong:G2">b</w>') + ' <w lemma="strong:G1">a</w>')),
            [['a', 'G1', '', [{'replaces': 0, 'words': [['b', 'G2']], 'before': True}]]],
        )

    def test_other_segments_are_text(self):
        self.assertEqual(
            tidyWords(words('<seg type="x-foo">in principio</seg>')),
            [['in principio']],
        )


class Versification(unittest.TestCase):
    def test_unknown_versification_is_read_as_kjv(self):
        # eBible's rmn2021eb and others say SynodalP, which SWORD doesn't
        # know, so their index was made with the KJV's verses.
        module = {'versification': 'SynodalP'}
        self.assertEqual(useKnownVersification(module), 'SynodalP')
        self.assertEqual(module['versification'], 'KJV')

    def test_known_versifications_are_kept(self):
        for name in ('KJV', 'Leningrad', 'SynodalProt', 'NRSVA', 'synodal'):
            with self.subTest(name=name):
                module = {'versification': name}
                self.assertIsNone(useKnownVersification(module))
                self.assertEqual(module['versification'], name)

    def test_no_versification_is_left_alone(self):
        module = {}
        self.assertIsNone(useKnownVersification(module))
        self.assertEqual(module, {})



def pv(n, text):
    return (
        f'<div type="x-milestone" subType="x-preverse" sID="pv{n}"/><l sID="l{n}"/> '
        f'<div type="x-milestone" subType="x-preverse" eID="pv{n}"/>{text}<l eID="l{n}"/> '
    )


class PiledUpVerses(unittest.TestCase):
    # Verses a versification has no place for are stored at the end of the
    # chapter's last verse, as Jonah 2:11 is in rmn2021eb's Jonah 2:10.
    def test_verses_are_split_at_their_markers(self):
        self.assertEqual(
            splitPiledUpVerses(pv(70, 'ten') + pv(71, 'eleven') + pv(72, 'twelve')),
            [pv(70, 'ten'), pv(71, 'eleven'), pv(72, 'twelve')],
        )

    def test_a_verse_without_a_marker_stays_whole(self):
        for markup in ('just text', pv(70, 'ten'), ''):
            with self.subTest(markup=markup):
                self.assertEqual(splitPiledUpVerses(markup), [markup])

    def test_the_last_verse_may_have_no_marker(self):
        self.assertEqual(
            splitPiledUpVerses('ten ' + pv(71, 'eleven')),
            ['ten ', pv(71, 'eleven')],
        )

    def test_markup_before_the_first_marker_stays_with_it(self):
        self.assertEqual(
            splitPiledUpVerses('<lg sID="a"/> ' + pv(70, 'ten') + pv(71, 'eleven')),
            ['<lg sID="a"/> ' + pv(70, 'ten'), pv(71, 'eleven')],
        )

    def test_an_unclosed_marker_is_not_a_verse(self):
        markup = pv(70, 'ten') + '<div type="x-milestone" subType="x-preverse" sID="pv71"/>more'
        self.assertEqual(splitPiledUpVerses(markup), [markup])


if __name__ == '__main__':
    unittest.main()
