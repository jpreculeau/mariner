#!/usr/bin/env bash
#
# Makes the Debian package, inside a debian:<codename> container, from the
# root of the repository. A release and a build asked for on a branch both
# run this one script (.github/workflows/build-deb.yaml), so they cannot
# come apart.
#
#   dist/build-deb.sh CODENAME ARCH VERSION
#
#   CODENAME  bookworm or trixie
#   ARCH      amd64 or arm64 (the architecture the container runs as)
#   VERSION   the Debian upstream version: 2.0.0 for a release, 2.0.0~dev42
#             for a development build (Debian sorts `~` below the release).
#             Nothing else: the rules and Poetry would each spell another
#             shape their own way, and the build would stop half-way.
#
# The page (frontend/dist) must have been built before: Node.js is not
# installed here. The package lands in output/.
#
# Run with `--lib` as the first argument, the file only defines its
# functions (that is how the tests reach them).
#
# This changes the checkout it runs in (pyproject.toml, the first line of
# dist/debian/changelog, dist/requirements.txt, build folders). Running it
# a second time is fine: the first line of the changelog is replaced, not
# added to. A throwaway checkout is what it is meant for.

set -euo pipefail

usage() {
  echo "usage: build-deb.sh CODENAME ARCH VERSION" >&2
  echo "  CODENAME: bookworm | trixie    ARCH: amd64 | arm64" >&2
  echo "  VERSION:  2.0.0, or 2.0.0~dev42 for a development build" >&2
}

# Said before anything is installed or written: what is given reaches
# sed and the changelog.
validate_arguments() {
  local LC_ALL=C
  local version_shape='^[0-9]+\.[0-9]+\.[0-9]+(~dev[0-9]+)?$'
  if [ "$#" -ne 3 ]; then
    echo "ERROR: expected 3 arguments, got $#" >&2
    usage
    return 2
  fi
  case "$1" in
    bookworm | trixie) ;;
    *)
      echo "ERROR: unknown codename '$1'" >&2
      usage
      return 2
      ;;
  esac
  case "$2" in
    amd64 | arm64) ;;
    *)
      echo "ERROR: unknown architecture '$2'" >&2
      usage
      return 2
      ;;
  esac
  if ! [[ "$3" =~ $version_shape ]]; then
    echo "ERROR: '$3' is not a version" >&2
    usage
    return 2
  fi
  if ! above_the_original "$3"; then
    echo "ERROR: version '$3' is not above 1.1.0, the last of the original" >&2
    echo "  package: installed over it, apt would not take this one." >&2
    return 2
  fi
}

# Whether a version is above 1.1.0, the last one the original project
# published. This package is installed over the original's; with the
# same version or a lower one apt would keep what is there.
above_the_original() {
  local shape='^([0-9]+)\.([0-9]+)\.([0-9]+)'
  [[ "${1:-}" =~ $shape ]] || return 1
  local major=$((10#${BASH_REMATCH[1]})) minor=$((10#${BASH_REMATCH[2]}))
  local patch=$((10#${BASH_REMATCH[3]}))
  if [ "$major" -ne 1 ]; then
    [ "$major" -gt 1 ]
  elif [ "$minor" -ne 1 ]; then
    [ "$minor" -gt 1 ]
  else
    [ "$patch" -gt 0 ]
  fi
}

# The version the Debian package has, as Python and Poetry spell it.
#
# Debian writes a development version 2.0.0~dev42, which sorts below 2.0.0;
# Poetry takes only PEP 440 (2.0.0.dev42) and writes the sdist as
# mariner-2.0.0.dev42.tar.gz, which dist/debian/rules unpacks under that
# name too (it cuts the Debian version at the first `+` or `-`, so what is
# left is this version with `~`). A release version has no `~` and is
# the same in both.
python_version() {
  printf '%s\n' "${1//\~/.}"
}

# The package has what the printer's owner needs, wherever the files that
# make it put them. The unit is in /lib/systemd/system on bookworm and in
# /usr/lib/systemd/system on trixie.
check_contents() {
  local deb=$1 listing pattern missing=0
  listing=$(dpkg-deb -c "$deb")
  for pattern in \
    ' \./etc/mariner/config\.toml$' \
    ' \./etc/mariner/config\.d/$' \
    ' \./opt/venvs/mariner3d/dist/index\.html$' \
    ' \./(usr/)?lib/systemd/system/mariner3d\.service$' \
    ' \./usr/sbin/mariner3d-setup-pi$' \
    ' \./usr/share/polkit-1/rules\.d/50-mariner3d\.rules$'; do
    if ! grep -Eq "$pattern" <<<"$listing"; then
      echo "ERROR: $deb does not contain a file matching:$pattern" >&2
      missing=1
    fi
  done
  return "$missing"
}

# What the package asks for must be installable from the file alone.
check_dependencies() {
  local deb=$1 asked
  asked=$(dpkg-deb -f "$deb" Pre-Depends Depends || true)
  if grep -qi 'alejandro' <<<"$asked"; then
    echo "ERROR: $deb depends on a package of another repository:" >&2
    echo "$asked" >&2
    return 1
  fi
  # The virtualenv only works with the Python it was made with: the
  # package must say which, or one release's package installs on another
  # and does not start.
  if ! grep -Fq 'python3 (>=' <<<"$asked"; then
    echo "ERROR: $deb does not ask for the Python it was built with" >&2
    echo "  (no 'python3 (>=' in its dependencies):" >&2
    echo "$asked" >&2
    return 1
  fi
}

main() {
  validate_arguments "$@" || exit $?
  local codename=$1 arch=$2 version=$3
  local pyversion
  pyversion=$(python_version "$version")

  cd "$(dirname "${BASH_SOURCE[0]}")/.."
  local root
  root=$(pwd)

  export DEBIAN_FRONTEND=noninteractive
  apt-get update
  apt-get install -y --no-install-recommends \
    build-essential ca-certificates curl debhelper dh-virtualenv dpkg-dev \
    git libffi-dev libssl-dev libxml2-dev libxslt-dev \
    pkg-config python3 python3-dev python3-pip \
    python3-venv python3-virtualenv zlib1g-dev

  curl -sSL https://install.python-poetry.org | python3 -
  export PATH="/root/.local/bin:$PATH"

  poetry version "$pyversion"
  # Distinct Debian revisions per codename so the file names of the builds
  # differ (bookworm and trixie make different .deb contents).
  sed -i "1s/([^)]*)/(${version}-1+${codename})/" dist/debian/changelog

  # The page, built before this script
  test -f frontend/dist/index.html

  # Build Python sdist (used by dh-virtualenv)
  poetry build
  test -f "dist/mariner-${pyversion}.tar.gz" || {
    echo "ERROR: Poetry did not write dist/mariner-${pyversion}.tar.gz" >&2
    ls dist >&2
    exit 1
  }

  # Pin runtime dependencies to poetry.lock. dh-virtualenv resolves with
  # pip and ignores the lock, so without this the packaged venv drifts from
  # the tested set on any new upstream release.
  poetry self add poetry-plugin-export
  poetry export --only main --without-hashes \
    --format requirements.txt --output dist/requirements.txt

  # dpkg-buildpackage runs from dist/ where debian/ lives, and puts the
  # .deb files one directory up: in the root of the repository.
  rm -f "$root"/*.deb
  export DEB_BUILD_OPTIONS=noautodbgsym
  (cd dist && dpkg-buildpackage -us -uc -b)

  mkdir -p output
  rm -f output/*.deb
  cp "$root"/*.deb output/ 2>/dev/null || true
  compgen -G 'output/*.deb' >/dev/null || {
    echo "ERROR: No .deb files produced" >&2
    exit 1
  }

  local deb found
  for deb in output/*.deb; do
    # Fail fast if the architecture is not the one asked for (it would
    # give wrong APT metadata).
    found=$(dpkg-deb -f "$deb" Architecture)
    if [ "$found" != "$arch" ]; then
      echo "ERROR: $deb has Architecture=$found, expected $arch" >&2
      exit 1
    fi
    check_contents "$deb"
    check_dependencies "$deb"
  done

  echo "Depends/Pre-Depends (sanity check):"
  dpkg-deb -f output/mariner3d_*.deb Pre-Depends Depends || true
}

if [ "${1:-}" != "--lib" ]; then
  main "$@"
fi
