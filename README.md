# sword-to-json

**Python utility to convert Crosswire sword bible modules to JSON**



<br>

## Introduction

`sword-to-json` converts [Crosswire sword bible modules](http://crosswire.org/sword/modules/ModDisp.jsp?modType=Bibles "Jesus loves you") to JSON.

It reads each verse's markup: words and their Strong's numbers and grammar, divine names, words added by the translators, other readings, and verses that are merged or out of place. It tidies the spacing around punctuation, and leaves out headings, notes and verse numbers written into the text. It doesn't correct the text itself: see [Limitations](#limitations).

Under the hood `sword-to-json` uses the excellent [pysword](https://pypi.python.org/pypi/pysword "Jesus loves you")



<br>

## Examples

Check out the [bibles](/bibles "Jesus loves you") folder for examples of bible JSON generated using `sword-to-json`



<br>

## Usage

If our examples don't offer the translation you want, you can use `sword-to-json` to generate JSON from any sword module:

(1) Install [Python 3.6 or higher](https://www.python.org/downloads "Jesus loves you")

(2) Git clone this repo .. `git clone https://github.com/javascripture/sword-to-json.git`

(3) Move to the root folder .. `cd sword-to-json`

(4) Install dependencies .. `pip install -r requirements.txt`

(5) Place the ZIP file for each sword module you want to convert into the [sword-modules](/sword-modules "Jesus loves you") folder or a sub folder thereof

*NOTE: Download sword module ZIP files from [Crosswire](http://crosswire.org/sword/modules/ModDisp.jsp?modType=Bibles "Jesus loves you") or [Ebible](http://ebible.org/find  "Jesus loves you")*

(6) run .. `python sword_to_json.py`

(7) Wait for processing to complete

(8) The JSON for your chosen sword modules will appear in the [bibles](/bibles "Jesus loves you") folder



<br>

## Advanced Usage

At step (6) above you can run any of the following:

`python sword_to_json.py` Creates JSON for sword modules, skipping modules for which the JSON already exists

`python sword_to_json.py --overwrite` Creates JSON for sword modules without skipping

`python sword_to_json.py --partials` Creates JSON and partial JSON for sword modules, skipping as above

`python sword_to_json.py --npm` Creates JSON in the format used by [sync.bible](https://github.com/syncbible/sync.bible), with each verse as a list of words and their Strong's numbers, skipping as above

`python sword_to_json.py --npm --no-strongs` As above, but leaves out the Strong's numbers, keeping the words, labels such as `added`, and the grammar. Use it for modules whose numbers are wrong, such as eBible's that were tagged by machine. It applies to every module in `sword-modules`

`python sword_to_json.py --npm --strongs-from old/WEB.json` As above, but copies the Strong's numbers from another copy of the same Bible, in `--npm` format. Use it for modules whose numbers are wrong, such as eBible's that were tagged by machine, when an older copy has them right. Each verse is matched with the most alike verse in the copy, and each word found in both takes the copy's numbers: other words have none. See `py/copy_strongs.py`. It applies to every module in `sword-modules`, so convert the module on its own

Where a module has another reading (`<seg type="x-variant" subType="x-2">`, such as the Vulgate's Psalms from the Hebrew), the text is the main reading, and the other is a fourth item of the main reading's last word, after its Strong's numbers and grammar: `["αχας", "G881", "N-PRI", [{"replaces": 1, "words": [["αχαζ", "G881", "N-PRI"]]}]]`. `replaces` is how many words, ending with this one, the other reading is instead of: 0 means it's an addition after this word, and `"before": true` before it. An empty `words` means the other reading leaves the words out

*NOTE: Partial JSON only shows some of the bible data and is pretty printed. Its sole purpose is to help you understand the structure of the JSON and is otherwise useless.*

`python sword_to_json.py --overwrite --partials` Creates JSON and partial JSON for sword modules without skipping



<br>

## sync.bible

This is a copy of [danday74/sword-to-json](https://github.com/danday74/sword-to-json) with many fixes, used to make the Bibles in [sync.bible](https://github.com/syncbible/sync.bible). To convert one for it, run:

`python sword_to_json.py --overwrite --npm`

Some Bibles need more steps after this. See [sync.bible's guide](https://github.com/syncbible/sync.bible/blob/main/docs/bibles.md).



<br>

## Tests

`python -m unittest`



<br>

## Limitations

`sword-to-json` handles markup it recognises, but doesn't correct the text or the Strong's numbers of a module. Mistakes in a module come through as they are, and are best reported to its publisher.

For example, using the KJV sword module [Romans 16:27 KJV](https://www.blueletterbible.org/kjv/rom/16/27/s_1062027 "Jesus loves you") reads:

> To God only wise, be glory through Jesus Christ for ever. Amen. Written to the Romans from Corinthus, and sent by Phebe servant of the church at Cenchrea.

Whereas it should read:

> To God only wise, be glory through Jesus Christ for ever. Amen.

The additional text being present in the KJV but not forming part of the verse itself.



<br>

## Author Says

In case you weren't listening the first time, let me say it again:

> To God only wise, be glory through Jesus Christ for ever. Amen.

[Romans 16:27 KJV](https://www.blueletterbible.org/kjv/rom/16/27/s_1062027 "Jesus loves you")



<br><br><br>
