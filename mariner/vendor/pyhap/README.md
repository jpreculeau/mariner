# A part of HAP-python

[HAP-python](https://github.com/ikalchev/HAP-python), by Ivan Kalchev and others (`AUTHORS`), under the Apache License 2.0 (`LICENSE`). It speaks to Apple's Home. Here is only what Meepearl needs of it: no camera, no recording, no client.

It is kept here because HAP-python asks for orjson, which has known ways to write past its memory and no version that puts them right. `../plain_json.py`, which is Meepearl's own, does the same with Python's JSON.

Nothing here is changed by hand. `TAKEN_FROM` says which version it is, and `dist/take-hap-python.py` takes another one: see "The part of HAP-python that is kept here" in `docs/contributing.rst`.
