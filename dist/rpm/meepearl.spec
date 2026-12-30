# The package ships its own virtualenv, built against a pinned interpreter.
# Using the versioned python3.12 rather than plain python3 is what keeps the
# venv working: on EL9 python3 is 3.9, and where python3 moves to a new minor
# version a venv built against it stops finding its own site-packages.
%global python /usr/bin/python3.12

# Everything under /opt/venvs is third-party code bundled for runtime. rpm's
# automatic bytecompile would compile it with the system python3 (3.9 on EL9),
# and debuginfo extraction would split out symbols for wheels we did not build.
%global __brp_python_bytecompile %{nil}
%global debug_package %{nil}

Name:           meepearl
Version:        %{_version}
Release:        1%{?dist}
Summary:        Web application for controlling MSLA 3D Printers
# Apache-2.0 for mariner/vendor/pyhap and CC-BY-SA-4.0 for the rook in
# dist/test-pieces, whose licences go with them.
License:        MIT AND Apache-2.0 AND CC-BY-SA-4.0
URL:            https://github.com/jpreculeau/meepearl
Source0:        meepearl-%{version}.tar.gz

BuildRequires:  python3.12-devel
BuildRequires:  python3.12-pip
BuildRequires:  python3.12-setuptools
BuildRequires:  gcc
BuildRequires:  make
BuildRequires:  libffi-devel
BuildRequires:  openssl-devel
BuildRequires:  libxml2-devel
BuildRequires:  libxslt-devel
BuildRequires:  zlib-devel
BuildRequires:  systemd-rpm-macros

Requires:       python3.12
Requires:       libxml2
Requires:       libxslt
Requires:       zlib
Requires:       openssl
Requires:       polkit
# The package of Mariner 2 is taken away, and what it left is taken over.
Obsoletes:      mariner3d
Conflicts:      mariner3d

%description
Meepearl is a web interface for remotely controlling MSLA resin 3D printers
that use ChiTu-based controllers. It supports multiple file formats including
CTB, CBDDLP, FDG, and Photon files, with encrypted CTB support.
It is built on Mariner 2 (https://github.com/mariner3d/mariner).

%prep
# Nothing to unpack — we install from the pre-built sdist

%build
# Nothing to build — sdist and frontend are pre-built

%install
# Create virtualenv and install the package from sdist
%{python} -m venv %{buildroot}/opt/venvs/meepearl
# Pin dependencies to the versions in poetry.lock first, so the shipped venv
# matches what CI tested. pip would otherwise resolve them fresh from the
# sdist metadata and pick up newer releases.
if [ -f /build/dist/requirements.txt ]; then
    %{buildroot}/opt/venvs/meepearl/bin/pip install --no-cache-dir \
        -r /build/dist/requirements.txt
fi
%{buildroot}/opt/venvs/meepearl/bin/pip install --no-cache-dir \
    /root/rpmbuild/SOURCES/meepearl-%{version}.tar.gz

# Clean up virtualenv artifacts not needed at runtime
find %{buildroot}/opt/venvs/meepearl -type f -name "*.pyc" -delete
find %{buildroot}/opt/venvs/meepearl -name ".gitignore" -delete
sed -i "s|%{buildroot}||g" %{buildroot}/opt/venvs/meepearl/bin/* \
    %{buildroot}/opt/venvs/meepearl/pyvenv.cfg

# Install frontend assets into the virtualenv
cp -r /build/frontend/dist/ %{buildroot}/opt/venvs/meepearl/

# Install systemd services
install -D -m 0644 /build/dist/rpm/meepearl.service \
    %{buildroot}%{_unitdir}/meepearl.service
install -D -m 0644 /build/dist/rpm/meepearl-usb-gadget.service \
    %{buildroot}%{_unitdir}/meepearl-usb-gadget.service

# Install Raspberry Pi setup helper and USB gadget scripts
install -D -m 0755 /build/dist/scripts/meepearl-setup-pi \
    %{buildroot}%{_sbindir}/meepearl-setup-pi
install -D -m 0755 /build/dist/scripts/gadget-start \
    %{buildroot}%{_prefix}/lib/meepearl/gadget-start
install -D -m 0755 /build/dist/scripts/gadget-stop \
    %{buildroot}%{_prefix}/lib/meepearl/gadget-stop

# What takes over an installation of the package mariner3d
install -D -m 0755 /build/dist/scripts/take-over \
    %{buildroot}%{_prefix}/lib/meepearl/take-over

# The right to stop and restart the computer, for the buttons of the page
install -D -m 0644 /build/dist/polkit/50-meepearl.rules \
    %{buildroot}%{_datadir}/polkit-1/rules.d/50-meepearl.rules

# Install default config
install -D -m 0644 /build/config.toml \
    %{buildroot}%{_sysconfdir}/meepearl/config.toml

# The same, to know one that nobody changed (see take-over)
install -D -m 0644 /build/config.toml \
    %{buildroot}%{_prefix}/lib/meepearl/config.toml

# Where an installation script leaves settings of its own, read after the
# file above: the file is never edited, so an upgrade never asks about them
install -d -m 0755 %{buildroot}%{_sysconfdir}/meepearl/config.d

# The MIT license requires the copyright notice to ship with every copy
install -D -m 0644 /build/LICENSE.txt \
    %{buildroot}%{_licensedir}/%{name}/LICENSE.txt

# Create /usr/bin symlink
install -d %{buildroot}%{_bindir}
ln -sf /opt/venvs/meepearl/bin/meepearl %{buildroot}%{_bindir}/meepearl

%post
%systemd_post meepearl.service
%systemd_post meepearl-usb-gadget.service
# Said while the package mariner3d is still there: its removal, which comes
# next, switches its units off.
rm -f /run/meepearl-was-on
if [ "$1" -eq 1 ]; then
    if systemctl is-enabled --quiet mariner-usb-gadget.service 2>/dev/null; then
        systemctl enable meepearl-usb-gadget.service
        echo meepearl-usb-gadget.service >>/run/meepearl-was-on
    fi
    if systemctl is-enabled --quiet mariner3d.service 2>/dev/null; then
        systemctl enable meepearl.service
        echo meepearl.service >>/run/meepearl-was-on
    fi
fi

%posttrans
# Once the package mariner3d is gone, and nothing runs under its account.
%{_prefix}/lib/meepearl/take-over account || exit 1
if ! getent passwd meepearl >/dev/null; then
    # useradd makes the group too, and refuses to when it is there already.
    if getent group meepearl >/dev/null; then
        useradd -r -g meepearl -s /sbin/nologin -d /nonexistent meepearl
    else
        useradd -r -s /sbin/nologin -d /nonexistent meepearl
    fi || {
        echo "meepearl: the account \"meepearl\" was not made: Meepearl cannot run" >&2
        exit 1
    }
fi
usermod -aG dialout,video meepearl || :
%{_prefix}/lib/meepearl/take-over || :
if [ -e /run/meepearl-was-on ]; then
    xargs systemctl start </run/meepearl-was-on || :
    rm -f /run/meepearl-was-on
fi

%preun
%systemd_preun meepearl.service
%systemd_preun meepearl-usb-gadget.service

%postun
%systemd_postun_with_restart meepearl.service
%systemd_postun meepearl-usb-gadget.service

%files
%dir /opt/venvs/meepearl
/opt/venvs/meepearl/*
%{_bindir}/meepearl
%{_sbindir}/meepearl-setup-pi
%dir %{_prefix}/lib/meepearl
%{_prefix}/lib/meepearl/gadget-start
%{_prefix}/lib/meepearl/gadget-stop
%{_prefix}/lib/meepearl/take-over
%{_prefix}/lib/meepearl/config.toml
%{_unitdir}/meepearl.service
%{_unitdir}/meepearl-usb-gadget.service
%{_datadir}/polkit-1/rules.d/50-meepearl.rules
%dir %{_sysconfdir}/meepearl
%config(noreplace) %{_sysconfdir}/meepearl/config.toml
%dir %{_sysconfdir}/meepearl/config.d
%license %{_licensedir}/%{name}/LICENSE.txt

%changelog
* Thu Aug 03 2023 Alejandro Mora <mail@alejandro.md> - 0.3.1-1
- Added dark mode
- Upgrading dependencies
- Fixed Github Actions workflows execution issues
- Fixing exceptions after starting print

* Thu Aug 03 2023 Alejandro Mora <mail@alejandro.md> - 0.3.0-1
- Added support for encrypted .ctb files
- Upgrading dependencies
- Fixed Github Actions workflows execution issues

* Sat Apr 17 2021 Luiz Ribeiro <luizribeiro@gmail.com> - 0.2.0-1
- Added support for more printers
- .cbddlp and .fdg files are now supported in addition to .ctb
- Fixed bugs related to write buffers not being flushed after file upload
- Most recently uploaded files are now listed first
- Other small bug fixes and upgrades of dependencies

* Sat Oct 17 2020 Luiz Ribeiro <luizribeiro@gmail.com> - 0.1.1-1
- Fixed bug when a non-ctb file was under /mnt/usb_share
- Allow to delete non-ctb files from /mnt/usb_share

* Sun Oct 11 2020 Luiz Ribeiro <luizribeiro@gmail.com> - 0.1.0-1
- Initial release
