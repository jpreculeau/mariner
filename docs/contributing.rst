Contributing
============

.. highlight:: bash

Contributions to Meepearl are welcome! Both code and documentation are hosted on
our `GitHub repository <https://github.com/jpreculeau/meepearl>`_. If pull
requests are new to you, see `GitHub's documentation
<https://docs.github.com/en/github/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/about-pull-requests>`_.

This page covers setting up an environment to
:ref:`develop Meepearl itself <Development>` and to
:ref:`write documentation <Documentation>`.

Start with a checkout of the
`git repository <https://github.com/jpreculeau/meepearl>`_::

   $ git clone https://github.com/jpreculeau/meepearl.git


Development
-----------

Meepearl is developed largely on top of `Python <https://www.python.org/>`_,
`TypeScript <https://www.typescriptlang.org/>`_ and `React
<https://reactjs.org/>`_.

You need `Python 3.11 (or newer) <https://www.python.org/downloads/>`_ and
`Poetry <https://python-poetry.org/>`_, which manages the dependencies.

For frontend development, you also need `node.js
<https://nodejs.org/en/>`_ 22.13 or newer (which includes ``npm``).

Then set up the virtual environment, with all the Python dependencies::

   $ poetry install


Backend
~~~~~~~

The backend serves the HTTP requests of the frontend and communicates with
the printer. It is the core of everything, written in Python, and all of it
is in the ``mariner`` directory of the repository.

To run Meepearl locally::

   $ poetry run meepearl

.. note::
   Build the frontend's static resources first: see the :ref:`Frontend
   <Frontend>` section below.

The Pi Zero is a bit too slow for development: develop on another machine, or
use a Raspberry Pi 4 on your printer, which helps considerably and supports
OTG as well.

The backend tests run with `green <https://github.com/CleanCut/green>`_,
which Poetry installs with the development dependencies::

   $ poetry run green

Besides the tests, your code must:

* pass all `Flake8 <https://flake8.pycqa.org/en/latest/>`_ checks:
  ``poetry run flake8``
* be formatted with `Black <https://black.readthedocs.io/en/stable/>`_:
  ``poetry run black --check .``
* be type-checked with `pyre <https://pyre-check.org/>`_: ``poetry run pyre``

The code is `strictly typed
<https://pyre-check.org/docs/types-in-python/#strict-mode>`_. If Python
type-checking is new to you, `PEP 484
<https://www.python.org/dev/peps/pep-0484/>`_ gives a good overview of the
basics, and the ``typing`` `module documentation
<https://docs.python.org/3/library/typing.html>`_ is a good reference.


Frontend
~~~~~~~~

The frontend is largely written in `TypeScript
<https://www.typescriptlang.org/>`_ with `React <https://reactjs.org/>`_. The
UI is built with `Tailwind CSS <https://tailwindcss.com/>`_ and `shadcn/ui
<https://ui.shadcn.com/>`_ components. Data fetching is handled by `React Query
<https://tanstack.com/query>`_. We use `Vite <https://vitejs.dev/>`_ as the
build tool and ``npm`` to manage frontend dependencies.

All of its source code is in the ``frontend`` directory. ``cd`` into it and
install the JS dependencies::

   $ npm install

To run ``meepearl`` locally, package the frontend code into static resources
that the backend can serve::

   $ npm run build

The built assets go to ``frontend/dist``. The help of the page is this
documentation, except the page you are reading. Build it after the page, into
the same folder, with Sphinx installed
(``pip install -r docs/requirements.txt``)::

   $ docs/_guide/build.sh

You can now run Meepearl locally with ``poetry run meepearl``, as described in
the :ref:`Backend <Backend>` section.

For development, run the Vite dev server, which proxies API requests to the
Flask backend::

   $ npm run dev

The dev server speaks to Meepearl in the clear, which Meepearl refuses once it
serves its page over HTTPS, and it sends its requests to port 5050. The
``config.toml`` at the root of the repository, where you run Meepearl from, is
the one the package installs: port 5000, over HTTPS. (Meepearl run by hand reads
the first found of ``./config.toml``, ``~/.meepearl/config.toml`` and
``/etc/meepearl/config.toml``; on a computer where the package is installed, a
run as root reads ``/etc/meepearl/config.toml``, then the files of
``/etc/meepearl/config.d``, and nothing else, as the service does.
The package is taken to be installed where there is a system account named
``meepearl``, the one it makes; an account of that name that someone signs in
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
list it, and copy its licence to ``frontend/public/licenses/``: the SIL Open
Font License asks that it goes with the font.

Run the frontend tests with::

   $ npm test

As on the backend, check the style of your code, here with
`ESLint <https://eslint.org/>`_: ``npm run lint``.


Pre-commit Hooks
~~~~~~~~~~~~~~~~

A `GitHub Action <https://docs.github.com/en/actions>`_ runs the tests and the
style and typing checks on all commits and pull requests. You can also run them
locally before every commit with `pre-commit <https://pre-commit.com/>`_ (see
its `installation instructions <https://pre-commit.com/#installation>`_). Once
``pre-commit`` is installed, set up the hook from your local repository::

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

   $ sudo apt install ./meepearl_<version>-1+trixie_arm64.deb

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
a **draft** release, which nobody else sees. Download ``meepearl-update.txt``
from it and see where it comes from, then sign it::

   $ gh attestation verify meepearl-update.txt --repo jpreculeau/meepearl
   $ openssl pkeyutl -sign -rawin -inkey meepearl-1.key -in meepearl-update.txt -out meepearl-update.txt.sig

With a YubiKey, the second command is this one. It asks for the PIN, then waits a few
seconds for the YubiKey to be touched, and says ``Authentication error`` if it was not::

   $ yubico-piv-tool -a verify-pin --sign -s 9c -A ECCP256 -H SHA256 -i meepearl-update.txt -o meepearl-update.txt.sig

Either way, make sure that the check Meepearl makes answers
``Signature Verified Successfully`` with the ``.pem`` file of the key that signed::

   $ openssl pkeyutl -verify -rawin -pubin -inkey meepearl-1.pem -in meepearl-update.txt -sigfile meepearl-update.txt.sig

Add ``meepearl-update.txt.sig`` to the draft and publish it: only then do the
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

The Python code keeps the name of Mariner: the module is ``mariner/``, as there, since a merge
names its files and its imports by it. All that a user sees, types or finds on their computer
bears the name of Meepearl instead: the package, the commands, the services, the folders. So
does what Mariner does not have, such as the profiles of printers in ``meepearl/profiles``.
Where a merge brings the name Mariner to one of these, or to a text of the page, of a message
or of the documentation, write Meepearl instead, except where it says what comes from Mariner
or was tried with it: the first lines, the list of printers and the page on SDCP clients.
``mariner/tests/test_name.py`` fails where the old name of the package or of a folder comes
back, and ``git grep -w "Mariner 2"`` finds most of the other cases. Old entries of the
changelog, the credits and the license keep it too.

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

You can change the documentation from the GitHub UI itself and submit a pull
request, with nothing installed locally.

You can also change the documentation and preview it locally. All you
need is a checkout of the repository and `Python
3.11 (or newer) <https://www.python.org/downloads/>`_. Install what the
documentation is built with, from the root of the repository, in a virtual
environment (on Windows, activate it with ``.venv\Scripts\activate``)::

   $ python3 -m venv .venv
   $ . .venv/bin/activate
   $ pip install -r docs/requirements.txt

To build the documentation locally::

   $ cd docs
   $ make html
   $ sphinx-build -b html fr _build/html/fr

Then open ``docs/_build/html/index.html`` in your browser; the link at the
top of each page goes to the same page in the other language.

On Windows, run ``.\make.bat html`` instead of ``make html``.

The wiki of the repository is a copy of this guide, for whoever looks there first.
Nothing is written in it by hand: change ``docs/``, then copy it again, with
`pandoc <https://pandoc.org/>`_ installed::

   $ git clone https://github.com/jpreculeau/meepearl.wiki.git /tmp/wiki
   $ docs/_guide/build.sh /tmp/guide
   $ docs/_guide/wiki.py /tmp/guide /tmp/wiki

Look at what changed in ``/tmp/wiki``, then commit and push it from there.
