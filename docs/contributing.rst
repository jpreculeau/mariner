Contributing
============

.. highlight:: bash

Contributions to Meepearl are welcome! Both code and documentation are hosted on
our `GitHub repository <https://github.com/jpreculeau/meepearl>`_.  If you
are not familiar with GitHub and Pull Requests, we recommend for you to read
`GitHub's documentation
<https://docs.github.com/en/github/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/about-pull-requests>`_.

This document will guide you through setting up your development environment to
:ref:`develop Meepearl itself <Development>` and
:ref:`write documentation <Documentation>`.

Before diving into the sections below, make sure you have a checkout of the
`git repository <https://github.com/jpreculeau/meepearl>`_::

   $ git clone https://github.com/jpreculeau/meepearl.git


Development
-----------

Meepearl is developed largely on top of `Python <https://www.python.org/>`_,
`TypeScript <https://www.typescriptlang.org/>`_ and `React
<https://reactjs.org/>`_.

If you are interested to help with development, first make sure that you have
`Python 3.11 (or newer) <https://www.python.org/downloads/>`_ installed. We also
use `Poetry <https://python-poetry.org/>`_ for dependency management, so you
should have that installed as well.

If you would like to do frontend development, you should have `node.js
<https://nodejs.org/en/>`_ 22.13 or newer installed (which includes ``npm``).

Once you have those dependencies installed, you can get your virtual
environment setup with all the required Python dependencies with ``poetry``::

   $ poetry install


Backend
~~~~~~~

The Meepearl backend code is responsible for serving HTTP requests from the
frontend and communicating with the printer. It's the core of everything and
written in Python. All of the code is within the ``mariner`` directory of the
Git repository.

If you would like to run Meepearl locally, you can do so with the following
command::

   $ poetry run mariner

.. note::
   Before running Meepearl locally, you will want to build the frontend's static
   resources first. Make sure to follow the instructions from the :ref:`Frontend
   <Frontend>` section below.

The Pi Zero is a bit too slow for development, so we recommend you to do
development from another machine or use a Raspberry Pi 4 on your printer
which will help considerably, since those models support OTG.

We use `green <https://github.com/CleanCut/green>`_ for running backend tests.
It is installed by Poetry along with the development dependencies, so you can
simply run the backend tests with this command::

   $ poetry run green

In addition to running tests, you will want to make sure your code:

* Passes all `Flake8 <https://flake8.pycqa.org/en/latest/>`_ checks:
  ``poetry run flake8``
* Is auto-formatted with `Black <https://black.readthedocs.io/en/stable/>`_:
  ``poetry run black --check .``
* Is type-checked with `pyre <https://pyre-check.org/>`_: ``poetry run pyre``

If you are not familiar with Python type-checking it is recommended for you to
get familiarized with it first, as the Meepearl code is `strictly typed
<https://pyre-check.org/docs/types-in-python/#strict-mode>`_. `PEP 484
<https://www.python.org/dev/peps/pep-0484/>`_ offers a good overview of the
basic functionality and the ``typing`` `module documentation
<https://docs.python.org/3/library/typing.html>`_ is a great resource as well.


Frontend
~~~~~~~~

The Meepearl frontend code is largely written in `TypeScript
<https://www.typescriptlang.org/>`_ with `React <https://reactjs.org/>`_. The
UI is built with `Tailwind CSS <https://tailwindcss.com/>`_ and `shadcn/ui
<https://ui.shadcn.com/>`_ components. Data fetching is handled by `React Query
<https://tanstack.com/query>`_. We use `Vite <https://vitejs.dev/>`_ as the
build tool and ``npm`` to manage frontend dependencies.

All of the frontend source code lives in the ``frontend`` directory. So ``cd``
into that directory and install the JS dependencies with::

   $ npm install

In order to run ``mariner`` locally, you will want to package the frontend code
into a static resource that can be served by the backend. Do this with::

   $ npm run build

If successful, the built assets will be generated under ``frontend/dist``. The
help of the page is this documentation, but for the page you are reading. Build
it once the page is, into the same folder, with Sphinx installed
(``pip install -r docs/requirements.txt``)::

   $ docs/_guide/build.sh

Now you should be able to run Meepearl locally with ``poetry run mariner`` as
described on the :ref:`Backend <Backend>` section.

For development, you can run the Vite dev server which proxies API requests to
the Flask backend::

   $ npm run dev

The dev server speaks to Meepearl in the clear, which Meepearl refuses once it
serves its page over HTTPS, and it sends its requests to port 5050. The
``config.toml`` at the root of the repository, where you run Meepearl from, is
the one the package installs: port 5000, over HTTPS. (Meepearl run by hand reads
the first found of ``./config.toml``, ``~/.mariner/config.toml`` and
``/etc/mariner/config.toml``; on a computer where the package is installed, a
run as root reads ``/etc/mariner/config.toml``, then the files of
``/etc/mariner/config.d``, and nothing else, as the service does.
The package is taken to be installed where there is a system account named
``mariner``, the one it makes; an account of that name that someone signs in
with changes nothing.) For development, set the port under
``[http]`` to 5050, and under ``[https]`` put ``enabled = false`` in place of
the line ``#enabled = true`` (without the ``#``). Do not add these tables a
second time: a table written twice is refused. Do not commit that change. The
two tables then hold::

   [http]
   port = 5050
   [https]
   enabled = false

Every text of the page is in ``frontend/src/lib/i18n/en.ts``, and in French
in ``fr.ts``; a test fails when the two do not hold the same texts. To add a
language, add its file next to them and list it in ``core.ts``. A refusal of
the server is put into the page's language by its code (``error.<code>``): a
test reads the server's source and fails when a code has no text.

The page fetches nothing from another site. Its typefaces come from the
``@fontsource`` packages and are listed in ``frontend/src/lib/fonts.ts``;
the build copies them next to the page. Those that vary in weight are
imported in ``frontend/src/main.tsx``; OpenDyslexic is declared in
``frontend/src/index.css``, one ``@font-face`` per weight, so that only its
``woff2`` files are carried. To add one, add its package, import or declare
the weights used (a test fails if an older ``.woff`` file comes with it),
list it, and
copy its licence to ``frontend/public/licenses/``: the SIL Open Font
License asks that it goes with the font.

You can run the frontend tests with the following command::

   $ npm test

Just like on the backend, we use a few tools to hold the style guidelines and
best practices of the codebase. So make sure to do these checks on your code:

* `ESLint <https://eslint.org/>`_ issues with: ``npm run lint``


Pre-commit Hooks
~~~~~~~~~~~~~~~~

We run tests, style and typing checks automatically on all commits and pull
requests with a `GitHub Action <https://docs.github.com/en/actions>`_. However,
you can also automatically run those locally before every commit you make with
`pre-commit <https://pre-commit.com/>`_. See pre-commit's `installation instructions
<https://pre-commit.com/#installation>`_ for more information. Once you have
``pre-commit`` installed, setup the mariner hook by running this from your local
repository::

   $ pre-commit install

Once the pre-commit hook is installed, each commit to your local Meepearl
repository runs the style checks, ESLint, Prettier and tsc;
``pre-commit install --hook-type pre-push`` adds the slower checks before each
push. pyre and green run only on the GitHub Action.


Building the Debian package
~~~~~~~~~~~~~~~~~~~~~~~~~~~

To try a branch on a Raspberry Pi, a ``.deb`` can be built without a release.
Push a branch named ``build-deb/<anything>``, or use the "Run workflow" button
of "Build .deb on demand" under *Actions* (it shows once the workflow is on the
default branch), and pick the Debian release and the architecture: ``trixie``
and ``arm64`` are for a Raspberry Pi on 64-bit Raspberry Pi OS. The package is
on the page of the run, kept for 7 days, with a version such as
``2.0.0~dev42``. Downloading it takes being signed in to GitHub; it comes as a
``.zip`` to unpack. Install the package from the folder it is in::

   $ sudo apt install ./mariner3d_<version>-1+trixie_arm64.deb

A release is made by the same script, ``dist/build-deb.sh``.

Publishing a version
~~~~~~~~~~~~~~~~~~~~

A version is signed with a key that never goes on GitHub, so that whoever took over
the account could not have a Meepearl install what they made. Two keys are made
once, on a computer of yours, each under a password, the second kept
elsewhere for the day the first is lost::

   $ openssl genpkey -algorithm ed25519 -aes256 -out meepearl-1.key
   $ openssl pkey -in meepearl-1.key -pubout -out meepearl-1.pem

A YubiKey with PIV does it better: it makes the key inside, and never gives it out.
Change its PIN, its PUK and its management key first if they are those of the
factory, and see that nothing is in the slot 9c, which this command would replace::

   $ ykman piv keys generate --algorithm ECCP256 --pin-policy ALWAYS --touch-policy ALWAYS 9c meepearl-1.pem

``ykman piv info`` tells both. Do the same with a second YubiKey, for ``meepearl-2.pem``.

Only the ``.pem`` files, which are public, go in ``dist/update-keys``. A package of
a version is not made without one.

Before the first version, look in :doc:`install`, in both languages, and in the two README
files for what says that there is no version yet, and put it right.

Pushing a tag such as ``v2.0.0`` runs every check, builds the packages and leaves
a **draft** release, which nobody else sees. Download ``mariner3d-update.txt``
from it and see where it comes from, then sign it::

   $ gh attestation verify mariner3d-update.txt --repo jpreculeau/meepearl
   $ openssl pkeyutl -sign -rawin -inkey meepearl-1.key -in mariner3d-update.txt -out mariner3d-update.txt.sig

With a YubiKey, the second command is this one. It asks for the PIN, then waits a few
seconds for the YubiKey to be touched, and says ``Authentication error`` if it was not::

   $ yubico-piv-tool -a verify-pin --sign -s 9c -A ECCP256 -H SHA256 -i mariner3d-update.txt -o mariner3d-update.txt.sig

Either way, make sure that the check Meepearl makes answers
``Signature Verified Successfully`` with the ``.pem`` file of the key that signed::

   $ openssl pkeyutl -verify -rawin -pubin -inkey meepearl-1.pem -in mariner3d-update.txt -sigfile mariner3d-update.txt.sig

Add ``mariner3d-update.txt.sig`` to the draft and publish it: only then do the
Meepearls in place find it, and only then is the Docker image of that version made
and published. The signature is that of the packages; it does not cover the image.

What the packages are built with is pinned: Poetry and its plugin to a version, and
what Meepearl depends on to the very files ``poetry.lock`` names, by their
fingerprints. The packages for ``armhf`` are the exception: their parts come
compiled for the Pi Zero W from `piwheels <https://www.piwheels.org/>`_, whose files
are not those of the lock, so that only their versions are pinned.


Taking in the work of the original project
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl is a tool of its own, built on `Mariner 2
<https://github.com/mariner3d/mariner>`_, to which it owes a great deal. What is
done there and is of use here is taken in by a merge, for its authors to stay in
the history::

   $ git remote add upstream https://github.com/mariner3d/mariner.git
   $ git fetch upstream
   $ git log --oneline HEAD..upstream/master
   $ git merge upstream/master

The names inside are still those of Mariner: the package ``mariner3d``, the command
``mariner``, the folders, the settings and the names in the code. They are to stay
so for these merges to be easy, and for those who upgrade. Where a merge brings
the name Mariner to a text of the page, of a message or of the documentation, write
Meepearl instead, except where it says what comes from Mariner or was tried with it: the
first lines, the list of printers and the page on SDCP clients.
``git grep -w "Mariner 2"`` finds most of them. Old entries of
the changelog, the credits and the license keep it too.

``CLAUDE.md``, at the root of the repository, says which files are to stay close to
those of the original, and what goes in files of its own.


The part of HAP-python that is kept here
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What speaks to Apple's Home is a part of `HAP-python
<https://github.com/ikalchev/HAP-python>`_, in ``mariner/vendor/pyhap``, without the
libraries it asks for and Meepearl has no use for. Its known advisories are
looked for with those of the libraries, but nothing tells of a new version by itself.
Nothing is changed there by hand. To take one, with its number in place of
``6.0.1``::

   $ pip download --no-deps HAP-python==6.0.1
   $ python dist/take-hap-python.py hap_python-6.0.1-py3-none-any.whl

Then read what changed with ``git diff``, compare what it asks for with
``pyproject.toml``, run the tests of ``mariner/server/tests/test_homekit.py``, and pair
a telephone again: some of what Meepearl adds, in
``mariner/server/homekit_accessory.py``, stands on how HAP-python is made inside.


Documentation
-------------

All of Meepearl's documentation (including this document!) is hosted on the
repository itself under the ``docs/`` directory, formatted with
`reStructuredText
<https://www.sphinx-doc.org/en/master/usage/restructuredtext/basics.html>`_.
It is in two languages: English in ``docs/``, French in ``docs/fr/``, with the
same file names. A page that is in French says what the English page says: the
tests check that the headings, the commands and the links are the same. The
documentation is published on GitHub Pages, English at the root of
https://jpreculeau.github.io/meepearl/ and French under ``/fr/``, by the workflow
``.github/workflows/docs-pages.yaml``, each time a change to ``docs/`` reaches
``master``.

If you would like to make changes to the documentation, you can make those from
the GitHub UI itself and submit those as Pull Requests without requiring any
local development.

You can also make changes to the documentation and preview them locally. All you
need is a local checkout of the repository from GitHub and `Python
3.11 (or newer) <https://www.python.org/downloads/>`_. Install what the
documentation is built with, from the root of the repository, in a virtual
environment (on Windows, activate it with ``.venv\Scripts\activate``)::

   $ python3 -m venv .venv
   $ . .venv/bin/activate
   $ pip install -r docs/requirements.txt

To build the documentation locally, just run the following commands::

   $ cd docs
   $ make html
   $ sphinx-build -b html fr _build/html/fr

Then just open ``docs/_build/html/index.html`` on your browser; the link at the
top of each page goes to the same page in the other language.

If you are building the documentation on Windows, there is a ``make.bat`` file
which you can run instead of ``make html``.

The wiki of the repository is a copy of this guide, for whoever looks there first.
Nothing is written in it by hand: change ``docs/``, then copy it again, with
`pandoc <https://pandoc.org/>`_ installed::

   $ git clone https://github.com/jpreculeau/meepearl.wiki.git /tmp/wiki
   $ docs/_guide/build.sh /tmp/guide
   $ docs/_guide/wiki.py /tmp/guide /tmp/wiki

Look at what changed in ``/tmp/wiki``, then commit and push it from there.
