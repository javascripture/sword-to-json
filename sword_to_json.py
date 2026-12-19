import unicodedata
import re
import argparse
import time
from pathlib import Path
from pysword.modules import SwordModules
from py.helpers import does_bible_json_exist
from py.helpers import write_bible_json
from py.Report import Report
from py.versions import lookup_version_abbr, lookup_version_name
from py.copy_strongs import copyStrongs
import json
from xml.dom import minidom
import pysword.bible
import pysword.canons


def _cache_decompressed_blocks():
    """pysword decompresses a whole text block every time it reads a verse,
    and the converter reads every verse twice. Caching the most recent
    blocks makes conversion about 9 times faster, with identical output."""
    for cls in vars(pysword.bible).values():
        if not isinstance(cls, type) or '_decompressed_text' not in vars(cls):
            continue
        original = cls._decompressed_text

        def cached(self, testament, buf_num, original=original):
            cache = self.__dict__.setdefault('_block_cache', {})
            key = (testament, buf_num)
            if key not in cache:
                if len(cache) > 64:
                    cache.clear()
                cache[key] = original(self, testament, buf_num)
            return cache[key]

        cls._decompressed_text = cached


_cache_decompressed_blocks()


# from pprint import pprint  # pprint(vars(book))
default_encoding = 'utf-8'

# Strong's dictionaries end at H8674 and G5624. Some modules (DutSVVA, ChiUn,
# GerSch) put grammar codes with the numbers, as in H1254 H8804: these go with
# the word's grammar instead, as TH8804, the way the KJV has them. ChiUn's
# prefixes, such as H9002, are kept.
GRAMMAR_CODE_RE = re.compile(r'^(?:strong:)?(?:H(?:867[5-9]|86[89]\d|8[7-9]\d\d)|G(?:562[5-9]|56[3-9]\d|5[7-9]\d\d))$')


def getStrongsFromNode(node):
    return ' '.join(l for l in getLemmasFromNode(node) if not GRAMMAR_CODE_RE.match(l))


def getGrammarCodesFromNode(node):
    return ' '.join('T' + l.replace('strong:', '') for l in getLemmasFromNode(node) if GRAMMAR_CODE_RE.match(l))


def joinWords(*values):
    return ' '.join(v for v in values if v)


def getLemmasFromNode(node):
    try:
        lemmaString = node.attributes['lemma']
        lemmaArray=[]
        letter = ''
        # Some modules join numbers with commas or "+": G3588,G0846 and
        # H5612+1697 (myajvb1840eb), or run them together: G1519G3588.
        for lemma in re.split(r'[ ,+]+|(?<=\d)(?=[GH]\d)|(?<=\d[a-z])(?=[GH]\d)', lemmaString.value):
            try:
                lemma.index('lemma')
            except:
                # A letter with no number (myajvb1840eb Ezekiel 4:10).
                if re.fullmatch(r'(?:strong:)?[GH]?', lemma):
                    continue
                # SpaRV1909 has a capital: Strong:H0430.
                lemma = re.sub(r'^Strong:', 'strong:', lemma)
                # A number without a letter takes the one before it in the
                # word: strong:H2549 strong:3117 in GerSch, and H5612+1697.
                if letter:
                    lemma = re.sub(r'^(?:strong:)?(?=\d+$)', letter, lemma)
                # Some modules pad numbers with several zeros: H00776.
                # Only the first of those joined with commas has a prefix.
                lemma = re.sub(r'^(?:strong:)?([GH])0+(?=\d)', r'\1', lemma)
                match = re.match(r'^(?:strong:)?([GH])\d', lemma)
                if match:
                    letter = match.group(1)
                lemmaArray.append(lemma)

        return lemmaArray
    except:
        return []

def getMorphFromNode(node):
    try:
        morph = node.attributes['morph'].value.replace('strongMorph:TH', 'TH').replace('robinson:', '')
    except:
        morph = ''
    return joinWords(getGrammarCodesFromNode(node), morph)

# Elements whose content is not verse text.
SKIPPED_ELEMENTS = ('note', 'title', 'rdg', 'scripRef')
# Elements handled specially in getTextArrayFromNode.
HANDLED_ELEMENTS = ('w', 'transChange', 'foreign', 'divineName', 'verse')


def textContent(node):
    """All the text in a node, leaving out notes and variant readings."""
    if node.nodeType == node.TEXT_NODE:
        return node.nodeValue
    if node.nodeName in SKIPPED_ELEMENTS:
        return ''
    return ''.join(textContent(child) for child in node.childNodes)


class Word(list):
    """A word, remembering whether the source had a space before it, whether
    it starts a module's main reading, and any other readings that end at it
    (see VARIANT READINGS below)."""
    space_before = True
    starts_reading = False
    readings = ()


def asWord(value):
    if isinstance(value, Word):
        return value
    word = Word(value)
    return word


# Whether the text converted so far ends with a space, while converting one
# verse. Lines, paragraphs and milestones count as spaces; notes don't.
_spacing = {'space': True}
BREAK_ELEMENTS = ('l', 'lg', 'lb', 'p', 'div', 'milestone', 'item', 'list', 'title', 'chapter', 'verse', 'br')


STRONGS_RE = re.compile(r'^[GH]\d')
VERSE_MARKER_RE = re.compile(r'\(\d+:\d+[a-z]?\)')


def isPunctuation(text):
    # Myanmar's marks are words, such as ၏ "of", though Unicode calls them
    # punctuation.
    return bool(text) and all(
        unicodedata.category(ch).startswith('P') and not 'က' <= ch <= '႟'
        for ch in text
    )


def hasLemma(node):
    return bool(node.attributes) and node.attributes.get('lemma') is not None


# VARIANT READINGS. SWORD marks a module's main reading
# <seg type="x-variant" subType="x-1"> and another reading subType="x-2",
# such as the Vulgate's Psalms from the Hebrew after the Gallican ones, or
# WHNU's Nestle-Aland readings after Westcott and Hort's. The main reading is
# the text. The other goes in a fourth item of the main reading's last word,
# as {"replaces": how many words, ending with this one, it's instead of,
# "words": its words}. 0 means it's an addition after this word.
def variantReading(node):
    """'main', 'other', or None if the node isn't a reading."""
    if (
        node.nodeType != node.ELEMENT_NODE
        or node.nodeName != 'seg'
        or node.getAttribute('type') != 'x-variant'
    ):
        return None
    return 'main' if node.getAttribute('subType') in ('', 'x-1') else 'other'


def addVariantReading(node, verseArray, strongs):
    if variantReading(node) == 'main':
        start = len(verseArray)
        for child in node.childNodes:
            verseArray = getTextArrayFromNode(child, verseArray, strongs)
        if len(verseArray) > start:
            verseArray[start] = asWord(verseArray[start])
            verseArray[start].starts_reading = True
        _spacing['after_main_reading'] = len(verseArray)
        return verseArray

    space = _spacing['space']
    _spacing['space'] = True
    words = []
    for child in node.childNodes:
        words = getTextArrayFromNode(child, words, strongs)
    _spacing['space'] = space
    after_main = _spacing.get('after_main_reading') == len(verseArray)
    if not words and not after_main:
        return verseArray
    # With no words, it leaves out the main reading (WHNU Matthew 6:8).
    reading = {
        'after_main': after_main,
        'words': [list(w) for w in tidyWords(words)],
    }
    if verseArray:
        verseArray[-1] = asWord(verseArray[-1])
        verseArray[-1].readings = tuple(verseArray[-1].readings) + (reading,)
    else:
        # Before any word: it goes on the first.
        _spacing.setdefault('readings_before', []).append(reading)
    return verseArray


def withReadings(words, extras):
    """The tidied words, with each word's other readings as a fourth item."""
    out = []
    for index, (word, extra) in enumerate(zip(words, extras)):
        readings = []
        for reading in extra['readings']:
            replaces = 0
            if reading.get('after_main'):
                start = next(
                    (j for j in range(index, -1, -1) if extras[j]['start']),
                    None,
                )
                if start is not None:
                    replaces = index - start + 1
            entry = {'replaces': replaces, 'words': reading['words']}
            if reading.get('before'):
                entry['before'] = True
            readings.append(entry)
        if readings and isinstance(word, list):
            word = list(word) + [''] * (3 - len(word)) + [readings]
        out.append(word)
    return out


def getTextArrayFromNode(node, verseArray, strongs=''):
    word = ''
    morph = ''

    if variantReading(node):
        return addVariantReading(node, verseArray, strongs)

    # Containers such as <list>, <item>, <lg>, <l>, <q>, <hi> and untagged
    # <seg> hold words of their own, so convert their children rather than
    # treating the whole container as a single word.
    if (
        node.nodeType == node.ELEMENT_NODE
        and node.nodeName not in HANDLED_ELEMENTS
        and node.nodeName not in SKIPPED_ELEMENTS
        and not hasLemma(node)
    ):
        if node.nodeName in BREAK_ELEMENTS:
            _spacing['space'] = True
        for child in node.childNodes:
            verseArray = getTextArrayFromNode(child, verseArray, strongs)
        if node.nodeName in BREAK_ELEMENTS:
            _spacing['space'] = True
        return verseArray

    if node.nodeName == 'w' or node.nodeName == 'item' or node.nodeName == 'seg':
        # Separate with a space: inside <transChange type="added"> this used
        # to give "addedH2098".
        strongs = ' '.join(s for s in (strongs, getStrongsFromNode(node)) if s)
        morph = getMorphFromNode(node)
        # All the word's text, not just its last child: <w>Whoever <note/></w>
        # used to lose "Whoever".
        word = textContent(node)
        for w in node.childNodes:
            if strongs == 'H3068' or strongs == 'H3069' or strongs == 'H3050': # an exception for divinename in the kjv)
                if w.nodeName == '#text':
                    # Text in the same word as the divine name keeps its
                    # Strong's number: "the" in KJV "the LORD" and "’s" in
                    # ESV "the LORD’s" (H3068).
                    text = w.nodeValue.strip()
                    if text:
                        # No dvnNm here: sync.bible uppercases dvnNm words,
                        # which turned "the LORD’s" into "the LORD’S".
                        verseArray.append( [ text, strongs ] + ( [ morph ] if morph else [] ) )
                if w.nodeName == 'divineName':
                    verseArray = getTextArrayFromNode(w, verseArray, strongs)
                    #for u in w.childNodes:
                    #    if u.nodeName == '#text':
                    #        word = u.nodeValue.strip()
        if strongs == 'H3068' or strongs == 'H3069' or strongs == 'H3050':
            # The children have been added above, so don't add the last one
            # again (it doubled "’s" in "the Lord’s").
            word = ''

    if node.nodeName == '#text':
        word = node.nodeValue
        # Where another edition's verse starts, as "(15:6)" between TR's
        # words. Only text that is nothing else: a verse that is all text is
        # one text node, so a reference in it is kept.
        if VERSE_MARKER_RE.fullmatch( word.strip() ):
            word = ''
    if node.nodeName == 'transChange':
        # Words added by the translators. Some modules (Worsley) leave out
        # the type: treat those as added too, instead of dropping them.
        strongs = node.getAttribute('type') or 'added'
        for w in node.childNodes:
            verseArray = getTextArrayFromNode(w, verseArray, strongs)

    # Keep all the text in <foreign> and <divineName>, e.g.
    # <divineName><w>Lord</w>’s</divineName> is "Lord’s", not "’s".
    if node.nodeName == 'foreign':
        for u in node.childNodes:
            if u.nodeName == 'w':
                strongs = ' '.join(s for s in (strongs, getStrongsFromNode(u)) if s)
                morph = joinWords(getGrammarCodesFromNode(u), getMorphFromNode(node))
                for x in u.childNodes:
                    word += x.nodeValue or ''
            elif u.nodeName == '#text':
                word += u.nodeValue
    if node.nodeName == 'divineName':
        for u in node.childNodes:
            if u.nodeName == 'w':
                strongs = ' '.join(s for s in (strongs, getStrongsFromNode(u)) if s)
                morph = joinWords(getGrammarCodesFromNode(u), getMorphFromNode(node))
                for x in u.childNodes:
                    word += x.nodeValue or ''
            elif u.nodeName == '#text':
                word += u.nodeValue
        strongs = 'dvnNm ' + strongs

    if word is None:
        word=''
    else:
        word=word.strip()

    if strongs is not None:
        # Strip stray spaces, e.g. "dvnNm " for a divine name outside a <w>.
        strongs = ' '.join(strongs.replace('strong:', '').split())

    if strongs and isPunctuation(word):
        # Some modules (engNET2016eb) give punctuation the number of a word
        # near it: <w lemma="strong:H1961">!</w>.
        strongs = ' '.join(s for s in strongs.split() if not STRONGS_RE.match(s))
        morph = ''

    textArray = None
    if word != '' and word != ' ':
        textArray = [ word ]
        if strongs != '':
            textArray = [ word, strongs ]
        if morph != '':
            textArray = [ word, strongs, morph ]

    if node.nodeName == 'verse':
        for verseNode in node.childNodes:
            textArray = [ verseNode.nodeValue ]

    raw = node.nodeValue if node.nodeName == '#text' and node.nodeValue else ''
    if textArray is not None:
        textArray = Word( textArray )
        textArray.space_before = _spacing['space'] or raw[:1].isspace()
        verseArray.append( textArray )
        _spacing['space'] = raw[-1:].isspace() if raw else False
    elif raw:
        # Whitespace on its own between words.
        _spacing['space'] = _spacing['space'] or raw.isspace() or raw[-1:].isspace()
    return verseArray

# Psalms with no title of their own in Hebrew.
UNTITLED_PSALMS = {
    1, 2, 10, 33, 43, 71, 91, 93, 94, 95, 96, 97, 99, 104, 105, 106, 107, 111,
    112, 113, 114, 115, 116, 117, 118, 119, 135, 136, 137, 146, 147, 148, 149,
    150,
}
# These modules mark the psalms' own titles ("A psalm of David, when he fled
# from Absalom") as if they were headings added by the publisher.
TITLES_AS_HEADINGS = {
    'GerTafel', 'JapKougo', 'Kekchi', 'NorthernAzeri', 'SpaRV1909', 'Noyes', 'acuNT2008eb', 'asmfb2017eb',
    'engT4T2014eb', 'gri1998eb', 'hmo1994eb', 'ify2009eb', 'izz2014eb',
    'kbq2014eb', 'kyg2001eb', 'lcp2018eb', 'mdyeth2015eb', 'rop2018eb',
    'spapddpt2022eb', 'tam2008eb', 'tbgN2009eb', 'tczchongthu2020eb',
    'tdx2023eb', 'wnc2001eb',
    'BBE', 'Dari', 'agu2011eb', 'aii2014eb', 'bru2015eb', 'cmnNCVt2010eb',
    'hui2002eb', 'ifa2014eb', 'ifk2004eb', 'nch2005eb', 'nhe2005eb',
    'nhw2005eb', 'nop2005eb', 'som2008eb', 'thaKJV2003eb', 'udu2005eb',
}
# These do the same, but only in some psalms.
TITLE_AS_HEADING_PSALMS = {
    'ben2006eb': {17}, 'pesOPV1895eb': {138}, 'vieovcb2015eb': {17},
    # The first half of the title only.
    'polubg2018eb': {18, 52, 54, 59, 88},
}


def hasPsalmTitleAsHeading( module, psalm ):
    if module == 'xtn2016eb' and psalm not in UNTITLED_PSALMS:
        # Marks them as references to parallel passages instead.
        return 'parallel'
    if module in TITLES_AS_HEADINGS and psalm in UNTITLED_PSALMS:
        # Only a heading translated from the Hebrew, with Strong's numbers,
        # such as SpaRV1909's "Aleluya" in Psalm 111.
        return 'tagged'
    return (
        module in TITLES_AS_HEADINGS and psalm not in UNTITLED_PSALMS
    ) or psalm in TITLE_AS_HEADING_PSALMS.get( module, () )


def hasStrongsNumbers( node ):
    return any(
        hasLemma( child ) or hasStrongsNumbers( child )
        for child in node.childNodes
        if child.nodeType == child.ELEMENT_NODE
    )


def getWordArrayFromNodes( bookName, nodes, verseArray, keep_headings=False ):
    verseArray = []
    _spacing.clear()
    _spacing['space'] = True
    after_acrostic = False
    for node in nodes:
        # The full stop after an acrostic letter (DutSVVA Psalm 25:2,
        # "<title type="acrostic">Beth</title>. Mijn") goes with the letter.
        if after_acrostic and node.nodeType == node.TEXT_NODE:
            node.nodeValue = re.sub( r'^\s*\.', '', node.nodeValue )
        after_acrostic = node.nodeName == 'title' and node.getAttribute('type') == 'acrostic'
        # Psalm superscriptions are part of the verse: titles marked canonical,
        # or type="psalm" where the module doesn't say otherwise (AraNAV).
        # Headings ("Book One", "Psalm 1", section headings), parallel-passage
        # references and acrostic letters ("ALEPH") are additions, not text.
        if (
            bookName == 'Psalms'
            and node.nodeName == 'title'
            and (
                node.getAttribute('canonical') == 'true'
                or (
                    node.getAttribute('type') == 'psalm'
                    and node.getAttribute('canonical') != 'false'
                )
                or (
                    keep_headings == 'parallel'
                    and node.getAttribute('type') == 'parallel'
                )
                or (
                    ( keep_headings is True or ( keep_headings == 'tagged' and hasStrongsNumbers( node ) ) )
                    and node.getAttribute('type') not in ( 'parallel', 'scope', 'chapter' )
                )
            )
            and node.getAttribute('type') != 'acrostic'
        ):
            for childNode in node.childNodes:
                verseArray = getTextArrayFromNode(childNode, verseArray)
        elif hasattr(node, 'nodeName') and node.nodeName == 'q':
            for childNode in node.childNodes:
                verseArray = getTextArrayFromNode(childNode, verseArray)
        else:
            verseArray = getTextArrayFromNode(node, verseArray)

    if _spacing.get('readings_before'):
        if verseArray:
            verseArray[0] = asWord(verseArray[0])
            before = {'before': True}
        else:
            # A verse that is only in the other reading (LXX Susanna 1:1)
            # gets a word with no text to hold it.
            verseArray = [Word([''])]
            before = {}
        verseArray[0].readings = tuple(
            dict(r, after_main=False, **before) for r in _spacing['readings_before']
        ) + tuple(verseArray[0].readings)
    return verseArray


OPENING_PUNCTUATION = '“‘"\'([{¿¡«‹'
CONTRACTION_ENDINGS = ( 't', 's', 'll', 're', 've', 'd', 'm' )


PUNCTUATION_ONLY_RE = re.compile(r'[^\w\s]+')
# Greek critical apparatus signs that open a variant reading, with an
# optional number (⸂2), belong to the word after them. The insertion mark ⸆
# stands on its own.
APPARATUS_OPENER_RE = re.compile(r'[⸀⸁⸂⸄⸉⸋]\d*')
# Punctuation sync.bible already shows without a space before it (closing
# brackets and quotes, full stops, commas…), matching its startsWithPunctuation.
APP_NO_SPACE_EXCEPTIONS = set('⸀⸁⸂⸄⸆⸉⸋¿¡"\'*†‡¶§/\\#%&@׀')


def appAttaches( text ):
    first = text[:1]
    if not first or first in APP_NO_SPACE_EXCEPTIONS:
        return False
    # ’ before a capital, ¡ or ¿ opens a quote ("der. ’Dzi"), unlike "’s".
    following = text[1:2]
    if first == '’' and following and ( following.isupper() or following in '¡¿' ):
        return False
    return unicodedata.category( first ) in ( 'Pe', 'Pf', 'Po' ) or first in '-‐‑־⸌⸍'


def tidyWords( verseArray ):
    """Space punctuation as the source does, and rejoin split contractions.

    Punctuation between words (a dash, a quote, a bracket) is a word of its
    own. If the source had no space before it, it joins the word before
    ("ever—"); if it had a space before but none after, it joins the word
    after ("“Why", "(is"). Otherwise it stays on its own, spaced. Opening
    punctuation at the end of untagged text also joins the next word, and
    contractions the module tags as two words are rejoined ("couldn’t")."""
    if not isinstance( verseArray, list ):
        return verseArray
    if not any(
        getattr( w, 'starts_reading', False ) or getattr( w, 'readings', () )
        for w in verseArray
    ):
        return _tidyWords( verseArray )[ 0 ]
    return withReadings( *_tidyWords( verseArray ) )


def _extra( word ):
    return {
        'start': getattr( word, 'starts_reading', False ),
        'readings': list( getattr( word, 'readings', () ) ),
    }


def _merge( extra, other ):
    extra[ 'start' ] = extra[ 'start' ] or other[ 'start' ]
    extra[ 'readings' ] += other[ 'readings' ]


def _tidyWords( verseArray ):
    """tidyWords, also giving each tidied word's readings (see VARIANT
    READINGS): words merged into another pass theirs on to it."""
    words = []
    for word in verseArray:
        # Keep an apparatus sign with its number (⸆2, ⸂3) when the module
        # puts the number in its own element.
        if (
            words
            and isinstance( word, list ) and len( word ) == 1 and isinstance( word[0], str )
            and re.fullmatch( r'\d+', word[0] )
            and not getattr( word, 'space_before', True )
            and isinstance( words[-1], list ) and len( words[-1] ) == 1
            and isinstance( words[-1][0], str ) and re.search( r'[⸀-⸏]$', words[-1][0] )
        ):
            merged = Word( [ words[-1][0] + word[0] ] )
            merged.space_before = getattr( words[-1], 'space_before', True )
            merged.starts_reading = getattr( words[-1], 'starts_reading', False ) or getattr( word, 'starts_reading', False )
            merged.readings = tuple( getattr( words[-1], 'readings', () ) ) + tuple( getattr( word, 'readings', () ) )
            words[-1] = merged
            continue
        words.append( word )
    tidied = []
    extras = []
    # Readings of words carried into the next word.
    carried = { 'start': False, 'readings': [] }
    carry = ''
    for index, word in enumerate( words ):
        extra = _extra( word )
        _merge( extra, carried )
        carried = { 'start': False, 'readings': [] }
        if not isinstance( word, list ) or not word or not isinstance( word[0], str ):
            tidied.append( word )
            extras.append( extra )
            continue
        space_before = getattr( word, 'space_before', True )
        following = words[ index + 1 ] if index + 1 < len( words ) else None
        space_after = getattr( following, 'space_before', True )
        word = list( word )
        text = carry + word[0]
        carry = ''
        untagged = len( word ) == 1
        previous_is_word = (
            tidied
            and isinstance( tidied[-1], list )
            and tidied[-1]
            and isinstance( tidied[-1][0], str )
        )
        if untagged and APPARATUS_OPENER_RE.fullmatch( text ) and following is not None:
            carry = text
            carried = extra
            continue
        if untagged and ( PUNCTUATION_ONLY_RE.fullmatch( text ) or re.fullmatch( r'[⸀-⸏]\d+', text ) ):
            if (
                not space_before
                and previous_is_word
                and not appAttaches( text )
                and not re.match( r'[⸀-⸏]', text )
            ):
                tidied[-1] = [ tidied[-1][0] + text ] + tidied[-1][1:]
                _merge( extras[-1], extra )
                continue
            if space_before and not space_after and following is not None:
                carry = text
                carried = extra
                continue
        if untagged and not space_before and previous_is_word:
            # Untagged text that starts with punctuation the source attaches
            # to the word before, e.g. the dash in 'earth</w>—that they'.
            match = re.match( r'([^\w\s]+)(?=\w)', text )
            if (
                match
                and not appAttaches( text )
                and not APPARATUS_OPENER_RE.match( text )
                and not re.match( '[' + re.escape( OPENING_PUNCTUATION ) + ']', text )
            ):
                tidied[-1] = [ tidied[-1][0] + match.group( 1 ) ] + tidied[-1][1:]
                text = text[ match.end(): ]
        if untagged:
            # Untagged text ending in opening punctuation, e.g. ', “', or in
            # any punctuation the next word follows without a space, e.g. the
            # dash in 'dijo: —Ven'.
            match = re.search( r'(?:^|\s)([' + re.escape( OPENING_PUNCTUATION ) + r']+)$', text )
            if not match and following is not None and not space_after:
                match = re.search( r'(?:^|\s)([^\w\s]+)$', text )
            if match:
                carry = match.group( 1 )
                text = text[ : match.start() ].strip()
                if not text:
                    carried = extra
                    continue
        if (
            previous_is_word
            and re.search( r"[’']$", tidied[-1][0] )
            and text in CONTRACTION_ENDINGS
        ):
            if len( tidied[-1] ) == 1 and not untagged:
                # Only the ending is tagged (deu1912eb, "Mose'<w>s</w>"), so
                # its word takes the ending's number.
                before, _, last = tidied[-1][0].rpartition( ' ' )
                if before.strip():
                    tidied[-1] = [ before.strip() ]
                    tidied.append( [ last + text ] + word[1:] )
                    extras.append( extra )
                else:
                    tidied[-1] = [ last + text ] + word[1:]
                    _merge( extras[-1], extra )
                continue
            tidied[-1] = [ tidied[-1][0] + text ] + tidied[-1][1:]
            _merge( extras[-1], extra )
            continue
        word[0] = text
        tidied.append( word )
        extras.append( extra )
    if carry:
        # Nothing follows, so it was a closing quote: attach it to the last word.
        # An opening bracket ("nau. [" continuing into the next verse) stays
        # on its own.
        opening_bracket = all( unicodedata.category( ch ) == 'Ps' for ch in carry )
        if not opening_bracket and tidied and isinstance( tidied[-1], list ) and tidied[-1] and isinstance( tidied[-1][0], str ):
            tidied[-1] = [ tidied[-1][0] + carry ] + tidied[-1][1:]
            _merge( extras[-1], carried )
        else:
            tidied.append( [ carry ] )
            extras.append( carried )
    elif tidied and ( carried[ 'start' ] or carried[ 'readings' ] ):
        _merge( extras[-1], carried )
    return tidied, extras


TAG_RE = re.compile(r'(<[^<>]*>)')
OSIS_ELEMENTS = {
    'a', 'abbr', 'caption', 'catchWord', 'cell', 'chapter', 'closer', 'date',
    'div', 'divineName', 'figure', 'foreign', 'head', 'hi', 'index',
    'inscription', 'item', 'l', 'label', 'lb', 'lg', 'list', 'milestone',
    'name', 'note', 'p', 'q', 'rdg', 'reference', 'row', 'salute', 'seg',
    'signed', 'speaker', 'table', 'title', 'transChange', 'verse', 'w',
    # ThML/HTML, used by some modules (ISV): <i>, <br />, <scripRef>…
    'b', 'br', 'em', 'font', 'i', 'scripRef', 'span', 'strong', 'sub', 'sup',
    'u',
}
# A tag cut off before its ">" (engwyc2018eb Ps 119:7), left as text.
TRUNCATED_TAG_RE = re.compile(r'<(?:' + '|'.join(sorted(OSIS_ELEMENTS)) + r')\b[^<>]*$')
# GBF formatting codes left in some modules (<FI>italic<Fi>, <FO>, <CM>,
# <WAHb>): dropped, keeping their text.
GBF_CODE_RE = re.compile(r'^(?:[FCTPQD][A-Za-z]|R[BFf]|J[A-Z]|W[A-Z][A-Za-z0-9]*)$')
TAG_PARTS_RE = re.compile(r'^<(/?)([A-Za-z][\w:.-]*)[^<>]*?(/?)>$')


def repairMarkup( text ):
    """Make a verse's markup parseable. Some modules open a tag in one verse
    and close it in another (a <title> spanning verses), leave tags open
    (AB's <verse>), or use < and & as text (<<Haw>>). Unpaired tags are
    removed but their text is kept, and stray < > & are escaped."""
    tokens = TAG_RE.split( text )
    kinds = []  # (index, 'start'|'end'|'self', name)
    for i, token in enumerate( tokens ):
        match = TAG_PARTS_RE.match( token ) if token.startswith( '<' ) else None
        if not match:
            continue
        closing, name, selfclosing = match.groups()
        # A GBF code is its letters, and for a Strong's number the number
        # (RusVZh "<WG 3972>"), and nothing else: "<To the Overcomer…>" in
        # JUB's psalm titles ("<<To the Overcomer…>>") is text.
        if GBF_CODE_RE.match( name ) and re.fullmatch( r'<' + re.escape( name ) + r'(?: ?\d+)?>', token ):
            kinds.append( ( i, 'drop', name ) )
        elif name in OSIS_ELEMENTS:
            kinds.append( ( i, 'end' if closing else 'self' if selfclosing else 'start', name ) )
        # Anything else, like <<Haw>> or <move/float>, is text.
    keep = set()
    stack = []
    for i, kind, name in kinds:
        if kind == 'self':
            keep.add( i )
        elif kind == 'start':
            stack.append( ( i, name ) )
        elif any( n == name for _, n in stack ):
            while stack:
                j, n = stack.pop()
                if n == name:
                    keep.update( ( i, j ) )
                    break
    tag_indexes = { i for i, _, _ in kinds }
    out = []
    for i, token in enumerate( tokens ):
        if i in tag_indexes:
            if i in keep:
                out.append( token )
        else:
            token = TRUNCATED_TAG_RE.sub( '', token )
            token = re.sub( r'&(?!#?\w+;)', '&amp;', token )
            out.append( token.replace( '<', '&lt;' ).replace( '>', '&gt;' ) )
    return ''.join( out )


# Some modules (FreLXXGiguet) have footnotes as escaped text: &lt;ref&gt;note
# &lt;/ref&gt;, sometimes without the closing tag, in which case the note ends
# at the first full stop followed by a comma or the end of the verse.
ESCAPED_NOTE_RE = re.compile(
    r'&lt;ref&gt;(?:&lt;ref&gt;)*(?:.*?&lt;/ref&gt;|.*?\.\)?(?=\s*,|\s*$))', re.S
)


# engNET2016eb has numbers written as text after their word, left over from
# the USFM it was made from: <seg><divineName>Lord</divineName></seg>|strong=
# "H3069", <hi type="italic">Hosanna</hi>|strong="G5614" or said|strong=
# "H0559". Text such as "’s" can come between the word and its number.
LEAKED_STRONGS = r'([^\s<>|]*)\|strong="([^"]+)"'
LEAKED_DIVINE_NAME_RE = re.compile(
    r'(<seg\b[^<>]*>\s*)<divineName>([^<>]*)</divineName>(\s*</seg>)' + LEAKED_STRONGS
)
LEAKED_MARKED_RE = re.compile(
    r'(<(seg|hi)\b[^<>]*>(?:(?!</?\2\b).)*</\2>)' + LEAKED_STRONGS
)
LEAKED_WORD_RE = re.compile(r'(?<![^\s>])([^\s<>|]+)\|strong="([^"]+)"')
LEAKED_ALONE_RE = re.compile(r'\s*\|strong="[^"]*"')


def repairLeakedStrongs( text ):
    def divineName( match ):
        start, name, end, after, number = match.groups()
        word = start + f'<divineName><w lemma="strong:{number}">{name}</w></divineName>' + end
        return word + ( f'<w lemma="strong:{number}">{after}</w>' if after else '' )

    text = LEAKED_DIVINE_NAME_RE.sub( divineName, text )
    text = LEAKED_MARKED_RE.sub( r'<w lemma="strong:\4">\1\3</w>', text )
    text = LEAKED_WORD_RE.sub( r'<w lemma="strong:\2">\1</w>', text )
    # After a space, there's no saying which word it was for.
    return LEAKED_ALONE_RE.sub( '', text )


# Byz leaves some words' text and number outside an empty <w>, and does so
# in its other readings too ("<seg ...>ζηλευε 0<w ...></w>"):
# "ειδον 3708<w lemma="strong:G5627 strong:G" ...></w>". Other empty <w> are
# left out, as there's no telling which text was theirs: ChiUn uses them for
# words it doesn't translate ("，<w lemma="strong:H03068"></w>"), and Byz for a
# second parsing of the word before.
EMPTY_WORD_RE = re.compile(r'(?<![^\s>])((?=[^\s<>]*[^\W\d_])[^\s<>]+) (\d+)<w lemma="([^"]*)"([^>]*)></w>')
BARE_LETTER_RE = re.compile(r'strong:([GH])(?=\s|$)')
# TR and Byz also leave a word's text alone before its empty <w>: "ηλθεν <w
# lemma="strong:G2064" morph="robinson:V-2AAI-3S"></w>". Only where the <w>
# has Greek grammar, as ChiUn's empty <w> come after text that isn't theirs
# ("至於<w lemma="strong:H09001 strong:H03605"></w>").
GREEK_EMPTY_WORD_RE = re.compile(r'(?<![^\s>])((?=[^\s<>]*[^\W\d_])[^\s<>]+) <w lemma="([^"]*strong:[GH]\d[^"]*)"( morph="robinson:[^"]*"[^>]*)></w>')


def repairEmptyWords( text ):
    def word( match ):
        text, number, lemma, rest = match.groups()
        # "ζηλευε 0" in Revelation 3:19: a word with no number.
        if number.strip( '0' ) == '':
            pass
        elif BARE_LETTER_RE.search( lemma ):
            lemma = BARE_LETTER_RE.sub( lambda m: f'strong:{m.group(1)}{number}', lemma, count=1 )
        else:
            letter = re.search( r'strong:([GH])', lemma )
            lemma = f'strong:{letter.group(1) if letter else "G"}{number} {lemma}'
        return f'<w lemma="{lemma}"{rest}>{text}</w>'

    text = EMPTY_WORD_RE.sub( word, text )
    return GREEK_EMPTY_WORD_RE.sub( r'<w lemma="\2"\3>\1</w>', text )


def getTextAsXML( dirtyText, cleanText ):
    #print(f'{dirtyText}')
    dirtyText = ESCAPED_NOTE_RE.sub( '', dirtyText )
    if '|strong="' in dirtyText:
        dirtyText = repairLeakedStrongs( dirtyText )
    if '></w>' in dirtyText:
        dirtyText = repairEmptyWords( dirtyText )
    try:
        xmldoc = minidom.parseString('<v>'+dirtyText+'</v>')
    except Exception as e:
        try:
            xmldoc = minidom.parseString('<v>'+repairMarkup(dirtyText)+'</v>')
        except Exception as e2:
            return False

    textAsXML = xmldoc.getElementsByTagName('v')
    return textAsXML[0].childNodes

STRONGS_NUMBER_RE = re.compile(r'^[GH]\d+[a-z]?$')


def withoutStrongs( verseArray ):
    """The verse without its Strong's numbers, for --no-strongs. Other labels
    (added, dvnNm) and the grammar are kept."""
    if not isinstance( verseArray, list ):
        return verseArray
    words = []
    for word in verseArray:
        if isinstance( word, list ) and len( word ) > 1:
            labels = ' '.join( l for l in word[1].split() if not STRONGS_NUMBER_RE.match( l ) )
            # The grammar, and any other readings, which lose their numbers too.
            grammar = [
                [ dict( reading, words=withoutStrongs( reading['words'] ) ) for reading in item ]
                if isinstance( item, list ) else item
                for item in word[2:]
            ]
            word = [ word[0], labels ] + grammar if labels or grammar else [ word[0] ]
        words.append( word )
    return words


def useKnownVersification( module ):
    """Read a module whose versification pysword doesn't know as KJV, as
    SWORD does. eBible's rmn2021eb and others say SynodalP, which isn't a
    SWORD versification, and their index was made with the KJV's: it's
    exactly the KJV's size, with every chapter where the KJV's is. Returns
    the unknown name, or None."""
    name = module.get( 'versification' )
    if name is None or name.lower() in pysword.canons.canons:
        return None
    module[ 'versification' ] = 'KJV'
    return name


PREVERSE_START_RE = re.compile(r'<div type="x-milestone" subType="x-preverse" sID="([^"]+)"/>')


def splitPiledUpVerses( markup ):
    """Verses a module's versification has no place for are stored at the end
    of the chapter's last verse: 821 in ukronpu2022eb's Psalms, and Job
    39:31-35 in fraLSG1910eb's Job 39:30. eBible's modules mark where most
    verses start with an x-preverse milestone, so split the verse there.
    Verses without a marker, which are common in prose, stay joined to the
    one before."""
    starts = [
        match.start() for match in PREVERSE_START_RE.finditer( markup )
        if f'eID="{match.group( 1 )}"' in markup[ match.end(): ]
    ]
    # Anything before the first marker that isn't text, such as the start of
    # a stanza, goes with it.
    if starts and not re.sub( r'<[^>]*>|\s', '', markup[ : starts[ 0 ] ] ):
        starts = starts[ 1: ]
    cuts = [ 0 ] + starts + [ len( markup ) ]
    return [ markup[ a:b ] for a, b in zip( cuts, cuts[ 1: ] ) ]


# noinspection PyProtectedMember
def get_bible_json(path, overwrite, npm, strongs=True, strongs_from=None):
    # load sword module
    modules = SwordModules(path)
    found_modules = modules.parse_modules()
    keys = found_modules.keys()
    assert len(keys) == 1
    sword_version = list(keys)[0]
    version = lookup_version_abbr(sword_version)
    module = found_modules[sword_version]
    report = Report(version)
    unknown_versification = useKnownVersification(module)

    print('==================================================')
    print(f'{version} - processing in progress, please wait')
    if unknown_versification:
        print(f'{version} - versification "{unknown_versification}" is unknown, so reading it as KJV, as SWORD does')
    # pprint(module)

    # get metadata
    language = module['lang']
    meta = {
        'description': module['description'] if module.get('description') and 'Strong' not in module['description'] else None,
        'source': 'sword',
        'swordVersion': module.get('version'),
        'swordVersionDate': module.get('swordversiondate'),
        'encoding': module['encoding'].lower() if module.get('encoding') else None,
        'language': language,
        'license': module['distributionlicense'] if module.get('distributionlicense') and 'Strong' not in module['distributionlicense'] else None,
        'copyright': module.get('copyright') or module.get('shortcopyright')
    }

    actual_encoding = meta['encoding']
    assert actual_encoding == default_encoding or actual_encoding is None, f'{version} - expected module encoding {default_encoding} but got {actual_encoding}'

    # skip if JSON exists
    exists_obj = does_bible_json_exist(version, language)
    if exists_obj['exists'] and not overwrite:
        print(f'{version} - skipping, already exists')
        return None

    # get raw bible books
    # noinspection PyBroadException
    try:
        bible = modules.get_bible_from_module(sword_version)
    except Exception as e:
        print(f'{version} - aborting, pysword failure .. {e}')
        return None

    assert bible._encoding == default_encoding or bible._encoding is None, f'{version} - expected bible encoding {default_encoding} but got {bible._encoding}'
    bible_structure = bible.get_structure()
    assert bible_structure._book_offsets is None

    if bible_structure._books.get('ot') is None:
        raw_books = bible_structure._books['nt']
        #print(f'{version} - aborting, old testament missing')
        #return None
    elif bible_structure._books.get('nt') is None:
        raw_books = bible_structure._books['ot']
        #print(f'{version} - aborting, new testament missing')
        #return None
    else:
        raw_books = bible_structure._books['ot'] + bible_structure._books['nt']
    ##assert len(raw_books) == 66

    # init processing
    start = time.time()
    chapter_count = 0
    verse_count = 0
    piled_up = 0

    # main processing
    books = []
    booksObj={}
    for book_idx, book in enumerate(raw_books):
        report.processed(book_idx + 1, book.osis_name, start)
        range_chapters = range(0, book.num_chapters)

        chapters = []
        chaptersObj=[]
        for chapter_idx in range_chapters:

            chapter_num = chapter_idx + 1
            raw_verses = book.get_indicies(chapter_num)

            verses = []
            versesObj = []
            previousDirtyText = None
            for verse_idx, xxxxx in enumerate(raw_verses):

                verse_num = verse_idx + 1
                verseArray = []

                try:
                    text = bible.get(books=[book.name], chapters=[chapter_num], verses=[verse_num], clean=True)
                    dirtyText = bible.get(books=[book.name], chapters=[chapter_num], verses=[verse_num], clean=False)
                    # Merged verses (e.g. Acts 1:16-17) are stored once and
                    # linked, so later numbers in the range return the same
                    # markup. Keep the text at the first number only.
                    if dirtyText.strip() and dirtyText == previousDirtyText:
                        dirtyText = ''
                        text = ''
                    else:
                        previousDirtyText = dirtyText
                    #print(f'{book.name} {chapter_num} {verse_num}')
                    keep_headings = (
                        book.name == 'Psalms'
                        and verse_num == 1
                        and hasPsalmTitleAsHeading( sword_version, chapter_num )
                    )
                    parts = (
                        splitPiledUpVerses( dirtyText )
                        if verse_num == len( raw_verses ) else [ dirtyText ]
                    )
                    for part_index, part in enumerate( parts ):
                        textAsXML = getTextAsXML( part, text )
                        if textAsXML and textAsXML != '':
                            verseArray = tidyWords( getWordArrayFromNodes( book.name, textAsXML, [], keep_headings ) )
                        elif text != '':
                            verseArray = text
                        if part_index < len( parts ) - 1:
                            # The last part is added below, like any verse.
                            if not strongs:
                                verseArray = withoutStrongs( verseArray )
                            versesObj.append( verseArray )
                            verseArray = []
                    if len( parts ) > 1:
                        piled_up += len( parts ) - 1

                except Exception as e:
                    if 'incorrect header' in str(e):
                        # pysword can't read the verse, so it's left out.
                        print( '\nWARNING: %s %s %d:%d can\'t be read, so it\'s left out' % ( version, book.name, chapter_num, verse_num ), flush=True )
                        text = None
                    else:
                        raise e

                # if text is not None and version == 'ASV':
                #     text = text.encode('latin-1').decode('cp1252')

                if text is not None:
                    # TIDYUP - trim
                    text = text.strip()

                if text == '':
                    text = None

                if text is not None:

                    # TIDYUP - remove double spaces
                    while '  ' in text:
                        text = text.replace('  ', ' ')

                    # TIDYUP - replace horrible chars
                    text = text.replace('\u2013', '-')
                    text = text.replace('\u2019', '\'')

                if ( text is not None and text != '' ):
                    verses.append({
                        'number': verse_num,
                        'text': text
                    })
                verse_count += 1
                # Keep empty verses (omitted or merged in this translation)
                # so that every verse stays at its own verse number.
                if not strongs:
                    verseArray = withoutStrongs( verseArray )
                versesObj.append(verseArray)

            # Empty verses at the end of a chapter can go; nothing after them
            # needs its position kept.
            while versesObj and not versesObj[-1]:
                versesObj.pop()

            if verses != []:
                chapters.append({
                    'number': chapter_num,
                    'verses': verses
                })
            chapter_count += 1
            chaptersObj.append(versesObj)

        while chaptersObj and not chaptersObj[-1]:
            chaptersObj.pop()

        if chapters != []:
            books.append({
                'name': book.osis_name,
                'verses_per_chapter': book.chapter_lengths,
                'chapters': chapters,
            })
        if chaptersObj != []:
            booksObj[book.name] = chaptersObj

    report.summary(len(books), chapter_count, verse_count)
    if piled_up:
        print(f'{version} - {piled_up} verses split from the end of a chapter\'s last verse')
    #assert chapter_count == 1189
    if npm:
        books = booksObj

    if strongs_from is not None:
        if not npm:
            raise ValueError('--strongs-from needs --npm')
        if isinstance(strongs_from, str):
            with open(strongs_from, encoding='utf-8') as old:
                strongs_from = json.load(old)
        result = copyStrongs({'books': books}, strongs_from)
        print(
            f"{version} - Strong's numbers copied for {result['matched']} of "
            f"{result['words']} words; {result['unmatchedVerses']} verses had no matching verse"
        )

    return {
        'version': version,
        'versionName': lookup_version_name(sword_version),
        'meta': meta,
        'books': books
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--overwrite', action='store_true')
    parser.add_argument('--partials', action='store_true')
    parser.add_argument('--npm', action='store_true')
    # For modules whose numbers are wrong, such as eBible's tagged by machine.
    parser.add_argument('--no-strongs', action='store_true', help="leave out the Strong's numbers")
    # For modules whose numbers are wrong, where an older copy of the same
    # Bible, in --npm format, has them right. See py/copy_strongs.py.
    parser.add_argument('--strongs-from', metavar='FILE', help="copy the Strong's numbers from this copy of the Bible")
    args = parser.parse_args()
    overwrite = args.overwrite
    partials = args.partials
    npm = args.npm

    paths = Path('sword-modules').glob('**/*.zip')
    for path in paths:
        bible = get_bible_json(str(path), overwrite, npm, strongs=not args.no_strongs, strongs_from=args.strongs_from)
        if bible is not None:
            write_bible_json(bible, partials, npm)


if __name__ == '__main__':
    main()
