import unittest

from sword_to_json import getTextAsXML, getWordArrayFromNodes, tidyWords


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


if __name__ == '__main__':
    unittest.main()
