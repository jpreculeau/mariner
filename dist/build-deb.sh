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
# The page (frontend/dist) and its guide (docs/_guide/build.sh) must have
# been built before: neither Node.js nor Sphinx is installed here. The package lands in output/.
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
}

# The version the Debian package has, as Python and Poetry spell it.
#
# Debian writes a development version 2.0.0~dev42, which sorts below 2.0.0;
# Poetry takes only PEP 440 (2.0.0.dev42) and writes the sdist as
# meepearl-2.0.0.dev42.tar.gz, which dist/debian/rules unpacks under that
# name too (it cuts the Debian version at the first `+` or `-`, so what is
# left is this version with `~`). A release version has no `~` and is
# the same in both.
python_version() {
  printf '%s\n' "${1//\~/.}"
}

# Poetry, and the plugin that writes the lock as pip reads it, to the version:
# what is released on the day of a build is not what makes it. The Dockerfile
# names the same two. PYTHON is the interpreter to put them on.
POETRY_VERSION=2.4.3
POETRY_EXPORT_VERSION=1.10.2
install_poetry() {
  local python=$1
  "$python" -m venv /opt/poetry
  /opt/poetry/bin/pip install --quiet --no-cache-dir \
    "poetry==$POETRY_VERSION" "poetry-plugin-export==$POETRY_EXPORT_VERSION"
  export PATH="/opt/poetry/bin:$PATH"
}

# The package has what the printer's owner needs, wherever the files that
# make it put them. The unit is in /lib/systemd/system on bookworm and in
# /usr/lib/systemd/system on trixie.
check_contents() {
  local deb=$1 listing pattern missing=0
  listing=$(dpkg-deb -c "$deb")
  for pattern in \
    ' \./etc/meepearl/config\.toml$' \
    ' \./etc/meepearl/config\.d/$' \
    ' \./opt/venvs/meepearl/dist/index\.html$' \
    ' \./opt/venvs/meepearl/dist/assets/index-.*\.js\.gz$' \
    ' \./opt/venvs/meepearl/dist/guide/en/contents\.json$' \
    ' \./opt/venvs/meepearl/dist/guide/en/contents\.json\.gz$' \
    ' \./opt/venvs/meepearl/dist/guide/fr/contents\.json$' \
    ' \./(usr/)?lib/systemd/system/meepearl\.service$' \
    ' \./(usr/)?lib/systemd/system/meepearl-acme-renew\.service$' \
    ' \./(usr/)?lib/systemd/system/meepearl-acme-renew\.timer$' \
    ' \./usr/lib/meepearl/acme-certificate$' \
    ' \./(usr/)?lib/systemd/system/meepearl-firewall\.service$' \
    ' \./(usr/)?lib/systemd/system/meepearl-firewall-undo\.service$' \
    ' \./usr/lib/meepearl/firewall-load$' \
    ' \./usr/lib/meepearl/take-over$' \
    ' \./opt/venvs/meepearl/lib/python3[^/]*/site-packages/meepearl/profiles/.*\.toml$' \
    ' \./usr/sbin/meepearl-setup-pi$' \
    ' \./usr/share/polkit-1/rules\.d/50-meepearl\.rules$' \
    ' \./usr/share/polkit-1/rules\.d/50-meepearl-update\.rules$'; do
    if ! grep -Eq "$pattern" <<<"$listing"; then
      echo "ERROR: $deb does not contain a file matching:$pattern" >&2
      missing=1
    fi
  done
  # A version that carries no key could never be updated from its page, nor be
  # given one afterwards. A build to try, which has a `~`, may do without.
  if [[ "$(dpkg-deb -f "$deb" Version)" != *~* ]] &&
    ! grep -Eq ' \./usr/lib/meepearl/update-keys/[^/]+\.pem$' <<<"$listing"; then
    echo "ERROR: $deb has no key to check updates with (dist/update-keys)" >&2
    missing=1
  fi
  return "$missing"
}

# Each block debhelper adds to a maintainer script, one after the other and
# each ended by a form feed. Its first line says who added it.
debhelper_blocks() {
  awk '
    /^# Automatically added by dh_installsystemd/ { inside = 1 }
    inside { print }
    inside && /^# End automatically added section/ { inside = 0; printf "\f" }
  ' "$1"
}

# The lines of a script as the shell reads them: a line that ends in a
# backslash goes on with the next one, a comment line does not. Reads the
# files given, or the standard input.
logical_lines() {
  awk '
    {
      line = buf $0
      buf = ""
      if (line !~ /^[[:space:]]*#/ && line ~ /\\$/) {
        buf = substr(line, 1, length(line) - 1)
        next
      }
      print line
    }
    END { if (buf != "") print buf }
  ' "$@"
}

# A script without the blocks debhelper added: what was written by hand.
without_debhelper_blocks() {
  awk '
    /^# Automatically added by dh_installsystemd/ { inside = 1 }
    !inside { print }
    inside && /^# End automatically added section/ { inside = 0 }
  ' "$1"
}

# The scripts debhelper makes from the rules are looked at, not only the
# rules: a package that would start Meepearl by itself, or stop it on an
# upgrade, fails here. DIR holds postinst, prerm and postrm as dpkg-deb -e
# unpacks them. A block names a unit with or without quotes.
check_maintainer_scripts() {
  local dir=$1 problems=0 block found=0 found_timer=0 found_firewall=0 lines
  local main='meepearl\.service' gadget='meepearl-usb-gadget\.service'
  local acme='meepearl-acme-renew\.(service|timer)'
  local acme_timer='meepearl-acme-renew\.timer'
  # The firewall: the service, and the static unit that takes its table away.
  local firewall='meepearl-firewall(-undo)?\.service'
  local firewall_service='meepearl-firewall\.service'
  local nft_line='^[[:space:]]*if command -v nft >/dev/null 2>&1; then nft delete table inet meepearl 2>/dev/null \|\| true; fi[[:space:]]*$'
  # The one stop written by hand, in prerm: on a removal, never an upgrade.
  # shellcheck disable=SC2016
  local our_stop='if [ "$1" = remove ] && [ -z "${2:-}" ] && [ -d /run/systemd/system ]; then deb-systemd-invoke stop meepearl.service meepearl-usb-gadget.service meepearl-acme-renew.timer meepearl-acme-renew.service meepearl-firewall.service || true; fi'
  # What a purge does to the Samba that the share part installed, in postrm:
  # stopped, or, if it has another use, told that the shared folder is gone.
  local samba_stop='systemctl disable --now smbd.service >/dev/null 2>&1 || true'
  local samba_reload='if [ -d /run/systemd/system ]; then systemctl try-reload-or-restart smbd.service >/dev/null 2>&1 || true; fi'
  local samba_again="if [ -n \"\$limited\" ]; then systemctl try-restart smbd.service >/dev/null 2>&1 || true; fi"
  local script
  local ours='^[[:space:]]*deb-systemd-invoke try-restart meepearl\.service([[:space:]]|$)'

  # postinst: one start of anything, ours; none inside a block of debhelper's.
  # Counted as many times as it is written, so a second one after a || or a ;
  # on our own line is found too.
  lines=$(logical_lines "$dir/postinst" 2>/dev/null | grep 'deb-systemd-invoke' || true)
  if [ -z "$lines" ]; then
    echo "ERROR: postinst has no deb-systemd-invoke line; expected exactly one:" >&2
    echo "  deb-systemd-invoke try-restart meepearl.service" >&2
    problems=1
  elif [ "$(grep -o 'deb-systemd-invoke' <<<"$lines" | wc -l)" -ne 1 ]; then
    echo "ERROR: postinst must have exactly one deb-systemd-invoke (try-restart" >&2
    echo "  meepearl.service), found:" >&2
    echo "$lines" >&2
    problems=1
  elif ! grep -Eq "$ours" <<<"$lines"; then
    echo "ERROR: postinst has a deb-systemd-invoke line that is not" >&2
    echo "  'deb-systemd-invoke try-restart meepearl.service':" >&2
    echo "$lines" >&2
    problems=1
  fi
  # No start, restart or enable by another command than deb-systemd-invoke
  # (the reload of the units does not match; the .service of a unit name is
  # not the service command; comment lines are skipped).
  lines=$(logical_lines "$dir/postinst" 2>/dev/null |
    grep -E '(^|[^-.[:alnum:]])(systemctl|service|invoke-rc\.d)[[:space:]].*(start|restart|enable)([[:space:]]|$)' |
    grep -vE '^[[:space:]]*#' || true)
  if [ -n "$lines" ]; then
    echo "ERROR: postinst starts, restarts or enables something by systemctl, service" >&2
    echo "  or invoke-rc.d, not by our deb-systemd-invoke line:" >&2
    echo "$lines" >&2
    problems=1
  fi
  # No unit of the firewall is started or enabled by a command, in any of the
  # three scripts (a stop is not a start; comment lines are skipped).
  for script in postinst prerm postrm; do
    lines=$(logical_lines "$dir/$script" 2>/dev/null |
      grep -E '(^|[^-.[:alnum:]])(systemctl|service|invoke-rc\.d|deb-systemd-invoke)[[:space:]].*(start|restart|enable)([[:space:]]|$)' |
      grep -vE '^[[:space:]]*#' | grep 'meepearl-firewall' || true)
    if [ -n "$lines" ]; then
      echo "ERROR: $script starts or enables a unit of the firewall:" >&2
      echo "$lines" >&2
      problems=1
    fi
  done
  # What is written by hand, outside the blocks debhelper added (its own
  # blocks hold an enable, guarded by debian-installed and was-enabled, and
  # the stop of an upgrade): no unit, whatever its name is written as, is
  # enabled by deb-systemd-helper, linked under a .wants folder, or stopped
  # (a stop is also a disable or a mask with --now), and prerm and postrm
  # start nothing (comment lines are skipped). Known to the letter, and let
  # through: the stop of prerm, and what postrm does to Samba.
  local by_hand
  for script in postinst prerm postrm; do
    by_hand=$(without_debhelper_blocks "$dir/$script" 2>/dev/null |
      logical_lines | grep -vE '^[[:space:]]*#' || true)
    if [ "$script" = prerm ]; then
      by_hand=$(tr -s ' ' <<<"$by_hand")
      if ! grep -Fxq "$our_stop" <<<"$by_hand"; then
        echo "ERROR: prerm does not stop Meepearl on a removal (is dist/debian/meepearl.prerm used?)" >&2
        problems=1
      fi
      by_hand=$(grep -Fxv "$our_stop" <<<"$by_hand" || true)
    elif [ "$script" = postrm ]; then
      by_hand=$(tr -s ' ' <<<"$by_hand" |
        grep -Fxv -e " $samba_stop" -e " $samba_reload" -e " $samba_again" || true)
    fi
    lines=$(grep -E '(^|[^-.[:alnum:]])deb-systemd-helper[[:space:]].*enable([[:space:]]|$)' <<<"$by_hand" || true)
    if [ -n "$lines" ]; then
      echo "ERROR: $script enables a unit by deb-systemd-helper outside a block debhelper added:" >&2
      echo "$lines" >&2
      problems=1
    fi
    lines=$(grep -E '\.wants/' <<<"$by_hand" || true)
    if [ -n "$lines" ]; then
      echo "ERROR: $script makes a link under a .wants folder:" >&2
      echo "$lines" >&2
      problems=1
    fi
    lines=$(grep -E '(^|[^-.[:alnum:]])(systemctl|service|invoke-rc\.d|deb-systemd-invoke)[[:space:]].*(stop|--now)([[:space:]]|$)' <<<"$by_hand" || true)
    if [ -n "$lines" ]; then
      echo "ERROR: $script stops a unit outside a block debhelper added:" >&2
      echo "$lines" >&2
      problems=1
    fi
    if [ "$script" != postinst ]; then
      lines=$(grep -E '(^|[^-.[:alnum:]])(systemctl|service|invoke-rc\.d|deb-systemd-invoke)[[:space:]].*(start|restart)([[:space:]]|$)' <<<"$by_hand" || true)
      if [ -n "$lines" ]; then
        echo "ERROR: $script starts a unit by hand:" >&2
        echo "$lines" >&2
        problems=1
      fi
    fi
  done
  while IFS= read -r -d $'\f' block; do
    if grep -q 'deb-systemd-invoke' <<<"$block"; then
      echo "ERROR: postinst has a deb-systemd-invoke inside a block debhelper added:" >&2
      grep 'deb-systemd-invoke' <<<"$block" >&2
      problems=1
    fi
    if grep -Eq "$main" <<<"$block"; then
      if ! grep -q 'debian-installed' <<<"$block"; then
        echo "ERROR: postinst: a block for meepearl.service lacks debian-installed" >&2
        problems=1
      fi
      if grep -q 'new installations run enable' <<<"$block"; then
        echo "ERROR: postinst: a block for meepearl.service says new installations run enable" >&2
        problems=1
      fi
    fi
    if grep -Eq "$gadget" <<<"$block" && grep -q 'was-enabled' <<<"$block"; then
      found=1
    fi
    # The renewal of the certificate is installed and left as it is: neither
    # enabled by a new installation nor started.
    if grep -Eq "$acme" <<<"$block"; then
      if ! grep -q 'debian-installed' <<<"$block"; then
        echo "ERROR: postinst: a block for the certificate renewal lacks debian-installed" >&2
        problems=1
      fi
      if grep -q 'new installations run enable' <<<"$block"; then
        echo "ERROR: postinst: a block for the certificate renewal says new installations run enable" >&2
        problems=1
      fi
      if grep -Eq "$acme_timer" <<<"$block"; then
        found_timer=1
      fi
    fi
    # The firewall is installed and left as it is, and so is the static unit
    # that takes its table away (if debhelper makes a block for it at all).
    if grep -Eq "$firewall" <<<"$block"; then
      if ! grep -q 'debian-installed' <<<"$block"; then
        echo "ERROR: postinst: a block for the firewall lacks debian-installed" >&2
        problems=1
      fi
      if grep -q 'new installations run enable' <<<"$block"; then
        echo "ERROR: postinst: a block for the firewall says new installations run enable" >&2
        problems=1
      fi
      if grep -Eq "$firewall_service" <<<"$block"; then
        found_firewall=1
      fi
    fi
  done < <(debhelper_blocks "$dir/postinst" 2>/dev/null)
  if [ "$found" -ne 1 ]; then
    echo "ERROR: postinst has no block for meepearl-usb-gadget.service with was-enabled" >&2
    problems=1
  fi
  if [ "$found_timer" -ne 1 ]; then
    echo "ERROR: postinst has no block for meepearl-acme-renew.timer" >&2
    problems=1
  fi
  if [ "$found_firewall" -ne 1 ]; then
    echo "ERROR: postinst has no block for meepearl-firewall.service" >&2
    problems=1
  fi

  # prerm: a stop only on removal, never an upgrade.
  while IFS= read -r -d $'\f' block; do
    grep -Eq "$main|$gadget|$acme|$firewall" <<<"$block" || continue
    if grep -q 'deb-systemd-invoke stop' <<<"$block" &&
      ! grep -Eq '"?[$]1"? = "?remove"?' <<<"$block"; then
      echo "ERROR: prerm: a block stops a unit without limiting it to remove" >&2
      problems=1
    fi
    if grep -q 'upgrade' <<<"$block"; then
      echo "ERROR: prerm: a block for one of the units mentions upgrade" >&2
      problems=1
    fi
  done < <(debhelper_blocks "$dir/prerm" 2>/dev/null)

  # postrm: the state debhelper keeps for meepearl.service, for the timer
  # of the renewal and for the firewall is purged.
  if ! grep -Eq "deb-systemd-helper purge .*$main" "$dir/postrm" 2>/dev/null; then
    echo "ERROR: postrm has no 'deb-systemd-helper purge' for meepearl.service" >&2
    problems=1
  fi
  if ! grep -Eq "deb-systemd-helper purge .*$acme_timer" "$dir/postrm" 2>/dev/null; then
    echo "ERROR: postrm has no 'deb-systemd-helper purge' for meepearl-acme-renew.timer" >&2
    problems=1
  fi
  if ! grep -Eq "deb-systemd-helper purge .*$firewall_service" "$dir/postrm" 2>/dev/null; then
    echo "ERROR: postrm has no 'deb-systemd-helper purge' for meepearl-firewall.service" >&2
    problems=1
  fi

  # Our own part of postrm: the files of the certificate part go on a purge.
  if ! grep -Eq '^[[:space:]]*rm -rf /etc/meepearl-acme([[:space:]]|$)' "$dir/postrm" 2>/dev/null; then
    echo "ERROR: postrm does not remove /etc/meepearl-acme on a purge (is dist/debian/meepearl.postrm used?)" >&2
    problems=1
  fi
  # A trial of the firewall may be waiting when the package goes, and the
  # program that would end it goes too: the postrm takes the table away.
  if ! grep -Eq "$nft_line" "$dir/postrm" 2>/dev/null; then
    echo "ERROR: postrm does not take Meepearl's firewall table away on a removal (is dist/debian/meepearl.postrm used?)" >&2
    problems=1
  fi

  [ "$problems" -eq 0 ] || return 1
  echo "maintainer scripts OK"
}

# On GitHub, what was wrong and the lines debhelper made go on the page of
# the run, each on one line: the log itself is only shown to who is signed in.
tell_github() {
  local dir=$1 problems=$2 script
  printf '::error title=maintainer scripts::%s\n' \
    "$(sed 's/$/ | /' "$problems" | tr -d '\n' | cut -c1-2000)"
  printf '::notice title=what debhelper made::%s\n' "$(
    for script in postinst prerm postrm; do
      printf '%s: ' "$script"
      grep -h 'deb-systemd' "$dir/$script" 2>/dev/null |
        sed 's/^[[:space:]]*//; s/$/ | /' | tr -d '\n'
    done | cut -c1-6000
  )"
}

# The scripts of the package, printed to the log first (a build that fails
# shows them), then looked at.
check_scripts() {
  local deb=$1 tmp problems script status=0
  tmp=$(mktemp -d)
  problems=$(mktemp)
  dpkg-deb -e "$deb" "$tmp"
  for script in postinst prerm postrm; do
    echo "===== $script of $deb ====="
    cat "$tmp/$script" 2>/dev/null || echo "(none)"
  done
  check_maintainer_scripts "$tmp" 2>"$problems" || status=$?
  cat "$problems" >&2
  if [ "$status" -ne 0 ] && [ -n "${GITHUB_ACTIONS:-}" ]; then
    tell_github "$tmp" "$problems"
  fi
  rm -rf "$tmp" "$problems"
  return "$status"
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

  install_poetry python3

  poetry version "$pyversion"
  # Distinct Debian revisions per codename so the file names of the builds
  # differ (bookworm and trixie make different .deb contents).
  sed -i "1s/([^)]*)/(${version}-1+${codename})/" dist/debian/changelog

  # The page and its guide, built before this script
  test -f frontend/dist/index.html
  test -f frontend/dist/guide/en/contents.json
  test -f frontend/dist/guide/fr/contents.json

  # Build Python sdist (used by dh-virtualenv)
  poetry build
  test -f "dist/meepearl-${pyversion}.tar.gz" || {
    echo "ERROR: Poetry did not write dist/meepearl-${pyversion}.tar.gz" >&2
    ls dist >&2
    exit 1
  }

  # Pin runtime dependencies to poetry.lock. dh-virtualenv resolves with
  # pip and ignores the lock, so without this the packaged venv drifts from
  # the tested set on any new upstream release. With the fingerprints of
  # their files, so that pip takes the very ones that were tested.
  poetry export --only main \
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
    check_scripts "$deb"
    check_dependencies "$deb"
  done

  echo "Depends/Pre-Depends (sanity check):"
  dpkg-deb -f output/meepearl_*.deb Pre-Depends Depends || true
}

if [ "${1:-}" != "--lib" ]; then
  main "$@"
fi
