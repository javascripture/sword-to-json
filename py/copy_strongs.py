"""Copy Strong's numbers from another copy of the same Bible (--strongs-from).

Ported from sync.bible's scripts/fix-ebible-strongs.js --from, so that it
gives the same result. eBible's current modules for some Bibles, such as the
WEB, were tagged by machine: they have no number below 1000, and "God" in
Genesis 1:1 is tagged "heavens". Where an older, correctly tagged copy of the
same translation exists, its numbers are copied onto the new text:

- Each verse is matched with the old verse whose words are most alike, at the
  same number or up to three verses either side in the same chapter.
- The two verses' words are lined up (longest common subsequence). A word
  found in both takes the old word's numbers. Any other word has none.
- Where the old copy tags a phrase ("the earth." H776), the matching words
  are kept together as one phrase with those numbers.

Only the numbers change, never the text. Anything in a tag that isn't a
Strong's number (such as "dvnNm" or "added") is kept.
"""
import re
import unicodedata

# Verses whose words are less alike than this aren't the same verse.
SAME_VERSE = 0.5
SEARCH = 3
# Also run together, as in "H4484H4484H8625".
STRONGS_RE = re.compile(r'^(?:[HG]\d+[a-z]?)+$', re.I)
NUMBER_RE = re.compile(r'^([HG])0*(\d+[a-z]?)$', re.I)
SPACES_RE = re.compile(r'\s+')


def normaliseStrongs(value):
    """'H0430' and 'h430' are both H430. Anything else is None."""
    match = NUMBER_RE.match(value)
    return match.group(1).upper() + match.group(2) if match else None


def normaliseWord(text):
    """Lower case, without punctuation or a possessive ’s."""
    text = re.sub(r'[’‘]', "'", text.lower())
    text = re.sub(r"'s$", '', text)
    return ''.join(ch for ch in text if unicodedata.category(ch)[0] in 'LN')


def isWordToken(token):
    return isinstance(token, list) and len(token) > 0 and isinstance(token[0], str)


def lemmaParts(token):
    parts = SPACES_RE.split(token[1]) if len(token) > 1 and isinstance(token[1], str) else []
    return (
        [p for p in parts if STRONGS_RE.match(p)],
        [p for p in parts if p and not STRONGS_RE.match(p)],
    )


def withStrongs(token, strongs):
    """The token with its Strong's numbers replaced."""
    text, rest = token[0], list(token[2:])
    lemma = ' '.join(lemmaParts(token)[1] + list(strongs))
    if not lemma and not any(value is not None for value in rest):
        return [text]
    # An empty label, not null, before the grammar, as the converter writes it.
    return [text, lemma] + rest


def stripVerse(verse):
    if not isinstance(verse, list):
        return verse
    return [withStrongs(t, []) if isWordToken(t) else t for t in verse]


def oldWords(verse):
    """The old verse's words, each with the phrase (token) it came from and
    that phrase's Strong's numbers."""
    words = []
    if not isinstance(verse, list):
        return words
    for phrase, token in enumerate(verse):
        if not isWordToken(token):
            continue
        strongs = [n for n in map(normaliseStrongs, lemmaParts(token)[0]) if n]
        for piece in SPACES_RE.split(token[0]):
            word = normaliseWord(piece)
            if word:
                words.append({'word': word, 'phrase': phrase, 'strongs': strongs})
    return words


def lineUp(a, b):
    """Pairs of indexes of the words the two lists share, in order."""
    cols = len(b) + 1
    table = [0] * ((len(a) + 1) * cols)
    for i in range(len(a) - 1, -1, -1):
        for j in range(len(b) - 1, -1, -1):
            table[i * cols + j] = (
                table[(i + 1) * cols + j + 1] + 1
                if a[i] == b[j]
                else max(table[(i + 1) * cols + j], table[i * cols + j + 1])
            )
    pairs = []
    i = j = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            pairs.append([i, j])
            i += 1
            j += 1
        elif table[(i + 1) * cols + j] >= table[i * cols + j + 1]:
            i += 1
        else:
            j += 1
    return pairs


def _commonLength(a, b):
    """The length of the longest common subsequence, as lineUp finds, but
    quicker: comparing each verse with seven others adds up."""
    if len(a) < len(b):
        a, b = b, a
    masks = {}
    for index, word in enumerate(b):
        masks[word] = masks.get(word, 0) | (1 << index)
    row = (1 << len(b)) - 1
    for word in a:
        match = masks.get(word, 0)
        found = row & match
        row = (row + found) | (row - found)
    return len(b) - bin(row & ((1 << len(b)) - 1)).count('1')


def likeness(a, b):
    if not a or not b:
        return 0
    return (2 * _commonLength(a, b)) / (len(a) + len(b))


def splitVerse(verse):
    """The verse as one token per word, without numbers. Tokens holding
    several words ("God said,") are split so each word can take its own."""
    tokens = []
    for token in verse:
        if not isWordToken(token):
            tokens.append(token)
            continue
        pieces = SPACES_RE.split(token[0].strip())
        if len(pieces) > 1 and len(token) == 1:
            tokens.extend([piece] for piece in pieces)
        else:
            tokens.append(withStrongs(token, []))
    return tokens


def verseWords(tokens):
    words = []
    for index, token in enumerate(tokens):
        if isWordToken(token):
            word = normaliseWord(token[0])
            if word:
                words.append({'word': word, 'index': index})
    return words


def transferVerse(verse, old):
    """Tag the verse from the matching old verse. Words of one old phrase
    that sit next to each other are joined back into one phrase."""
    tokens = splitVerse(verse)
    current = verseWords(tokens)
    pairs = lineUp([w['word'] for w in current], [w['word'] for w in old])
    phraseOf = {}
    for i, j in pairs:
        if old[j]['strongs']:
            phraseOf[current[i]['index']] = old[j]
    result = []
    index = 0
    while index < len(tokens):
        match = phraseOf.get(index)
        if not match:
            result.append(tokens[index])
            index += 1
            continue
        text = tokens[index][0]
        while True:
            # Punctuation between two words of the phrase ("son, whom") joins it.
            following = index + 1
            between = ''
            while (
                following < len(tokens)
                and isWordToken(tokens[following])
                and not normaliseWord(tokens[following][0])
                and following not in phraseOf
            ):
                between += tokens[following][0]
                following += 1
            if (phraseOf.get(following) or {}).get('phrase') != match['phrase']:
                break
            text += between + ' ' + tokens[following][0]
            index = following
        result.append(withStrongs([text] + tokens[index][1:], match['strongs']))
        index += 1
    return {'verse': result, 'matched': len(pairs), 'words': len(current)}


def copyStrongs(bible, oldBible):
    """Copy the numbers of oldBible onto bible, in place."""
    matched = words = unmatchedVerses = 0
    for book, chapters in bible['books'].items():
        for chapter, verses in enumerate(chapters):
            oldChapters = oldBible['books'].get(book) or []
            oldVerses = [
                oldWords(v)
                for v in (oldChapters[chapter] if chapter < len(oldChapters) else [])
            ]
            for index, verse in enumerate(verses):
                verses[index] = stripVerse(verse)
                if not isinstance(verse, list):
                    continue
                mine = [w['word'] for w in verseWords(splitVerse(verse))]
                if not mine:
                    continue
                words += len(mine)
                best = None
                bestLikeness = SAME_VERSE
                for other in range(max(0, index - SEARCH), min(len(oldVerses) - 1, index + SEARCH) + 1):
                    value = likeness(mine, [w['word'] for w in oldVerses[other]])
                    # Prefer the same verse number when it's as good.
                    if value > bestLikeness or (value == bestLikeness and other == index):
                        best = other
                        bestLikeness = value
                if best is None:
                    unmatchedVerses += 1
                    continue
                result = transferVerse(verse, oldVerses[best])
                verses[index] = result['verse']
                matched += result['matched']
    return {'matched': matched, 'words': words, 'unmatchedVerses': unmatchedVerses}
