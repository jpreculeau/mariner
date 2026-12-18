import configparser
import pathlib
import tomllib
from unittest import TestCase

from pyexpect import expect

ROOT = pathlib.Path(__file__).parent.parent.parent
UNITS = [
    ROOT / "dist" / "debian" / "mariner3d.service",
    ROOT / "dist" / "rpm" / "mariner3d.service",
]


def _service(unit: pathlib.Path) -> configparser.SectionProxy:
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read(unit)
    return parser["Service"]


class ServiceUnitTest(TestCase):
    def test_both_packages_ship_the_same_service(self) -> None:
        expect(UNITS[0].read_text()).to_equal(UNITS[1].read_text())

    def test_it_is_given_folders_of_its_own_to_keep_things_in(self) -> None:
        # The account has no home. Without them the key of sessions and
        # the password would not outlast a restart of the computer, and
        # the cache would be back in /tmp.
        service = _service(UNITS[0])
        expect(service["StateDirectory"]).to_equal("mariner")
        expect(service["StateDirectoryMode"]).to_equal("0700")
        expect(service["CacheDirectory"]).to_equal("mariner")
        expect(service["CacheDirectoryMode"]).to_equal("0700")

    def test_it_is_started_again_when_it_stops(self) -> None:
        # Also how it is restarted from the page, after a change of
        # settings: it stops, and is started again.
        service = _service(UNITS[0])
        expect(service["Restart"]).to_equal("always")

    def test_it_can_hold_more_files_open_than_a_crowd_makes_it(self) -> None:
        # Each connection and each file being sent is one: at the usual
        # ceiling of 1024, with none left, nobody else can come in.
        expect(_service(UNITS[0])["LimitNOFILE"]).to_equal("4096")

    def test_what_it_writes_to_the_log_has_a_ceiling(self) -> None:
        # Any device of the network can have lines written.
        service = _service(UNITS[0])
        expect(service["LogRateLimitIntervalSec"]).to_equal("30s")
        expect(int(service["LogRateLimitBurst"]) <= 1000).to_equal(True)

    def test_it_is_kept_from_what_it_has_no_use_for(self) -> None:
        service = _service(UNITS[0])
        for setting in (
            "NoNewPrivileges",
            "PrivateTmp",
            "ProtectKernelTunables",
            "ProtectKernelModules",
            "ProtectControlGroups",
            "RestrictSUIDSGID",
            "LockPersonality",
            "RestrictRealtime",
        ):
            expect(service[setting]).to_equal("true")
        expect(service["ProtectSystem"]).to_equal("full")
        expect(service["ProtectHome"]).to_equal("read-only")

    def test_it_can_still_reach_the_printer_and_the_network(self) -> None:
        # Nothing here may hide devices or close the network: the serial
        # port and the slicers' ports are what it is for.
        service = _service(UNITS[0])
        for setting in ("PrivateDevices", "PrivateNetwork", "DevicePolicy"):
            expect(setting in service).to_equal(False)
        expect(service["User"]).to_equal("mariner")


class WorkflowsTest(TestCase):
    def test_every_action_is_named_by_its_commit(self) -> None:
        # A tag can be moved to other code by whoever holds the action's
        # repository; a commit cannot. The workflows build what is
        # installed on printers, and hold the keys that publish it.
        import re

        found = 0
        for workflow in sorted((ROOT / ".github" / "workflows").glob("*.y*ml")):
            for line in workflow.read_text().splitlines():
                used = re.search(r"\buses:\s*(\S+)", line)
                if not used or used.group(1).startswith("./"):
                    continue
                found += 1
                expect(
                    bool(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", used.group(1)))
                ).to_equal(True)
                # The version it stands for, for whoever reads or updates it.
                expect(bool(re.search(r"#\s*v\d", line))).to_equal(True)
        expect(found > 10).to_equal(True)


class CertificateToolTest(TestCase):
    """The page is served over HTTPS with a certificate made by ``openssl``:
    wherever Mariner is installed from, the command comes with it."""

    def test_the_debian_package_asks_for_it(self) -> None:
        control = (ROOT / "dist" / "debian" / "control").read_text()
        depends = [line for line in control.splitlines() if line.startswith("Depends")]
        expect("openssl" in depends[0]).to_equal(True)

    def test_the_rpm_package_asks_for_it(self) -> None:
        spec = (ROOT / "dist" / "rpm" / "mariner3d.spec").read_text()
        expect("Requires:       openssl\n" in spec).to_equal(True)

    def test_the_image_has_it_and_opens_the_port(self) -> None:
        dockerfile = (ROOT / "Dockerfile").read_text()
        last_stage = dockerfile.rindex("FROM ")
        final = dockerfile[last_stage:]
        expect(" openssl" in final).to_equal(True)
        expect("EXPOSE 5000 5443" in final).to_equal(True)


class DependenciesTest(TestCase):
    def test_the_test_runner_is_not_installed_with_the_program(self) -> None:
        # green runs the tests; nothing at run time imports it, and what
        # is declared as a dependency is installed on every printer.
        project = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["poetry"]
        runtime = {name.lower() for name in project["dependencies"]}
        development = {name.lower() for name in project["group"]["dev"]["dependencies"]}
        expect("green" in runtime).to_equal(False)
        expect("green" in development).to_equal(True)

    def test_the_audit_looks_where_the_dependencies_are_installed(self) -> None:
        # Poetry keeps the environment out of the project here (poetry.toml),
        # and the tool that audits takes a folder that does not exist for one
        # with nothing wrong in it: the folder is asked of Poetry, and
        # checked to be there.
        kept_in_project = tomllib.loads((ROOT / "poetry.toml").read_text())[
            "virtualenvs"
        ]["in-project"]
        expect(kept_in_project).to_equal(False)
        workflow = (ROOT / ".github" / "workflows" / "ci.yaml").read_text()
        audit = workflow.split("dependency-audit:", 1)[1].split(
            "\n  frontend-build:", 1
        )[0]
        expect('pip-audit --path "$site"' in audit).to_equal(True)
        # Asked for once a week too: an advisory that appears is seen
        # without waiting for a change to be proposed.
        expect("schedule:" in workflow.split("jobs:", 1)[0]).to_equal(True)
        # The page's packages are installed as the lock has them, which is
        # what its own audit then looks at.
        page = workflow.split("\n  frontend-build:", 1)[1].split("\n  docs-build:", 1)[
            0
        ]
        expect("npm ci" in page).to_equal(True)
        expect("npm install" in page).to_equal(False)
        # And an advisory rated high stops a change, not only a critical one.
        expect("npm audit --omit=dev --audit-level=high" in page).to_equal(True)
        expect(".venv" in audit).to_equal(False)
        expect("sysconfig" in audit).to_equal(True)
        expect("test -d" in audit).to_equal(True)


class PageBuildTest(TestCase):
    # The tools that build the page ask for a recent Node.js, which the
    # distributions the packages are made for do not all have.
    def _node_asked_for(self) -> str:
        import json

        package = json.loads((ROOT / "frontend" / "package.json").read_text())
        return package["engines"]["node"].split(".")[0].lstrip("^")

    def test_the_checks_and_the_image_use_the_node_the_page_asks_for(self) -> None:
        major = self._node_asked_for()
        workflow = (ROOT / ".github" / "workflows" / "ci.yaml").read_text()
        expect(f'node-version: "{major}"' in workflow).to_equal(True)
        dockerfile = (ROOT / "Dockerfile").read_text()
        # On the machine that builds, whatever the image is for: the page
        # is the same for all, and its tools need not run emulated.
        expect(
            f"FROM --platform=$BUILDPLATFORM node:{major}-slim AS" in dockerfile
        ).to_equal(True)

    def test_a_release_builds_the_page_before_the_packages(self) -> None:
        # Once, with that Node.js and as the lock has the packages; the
        # distribution's own is not asked for, and each package checks
        # the page is there before it is made.
        major = self._node_asked_for()
        release = (ROOT / ".github" / "workflows" / "release.yaml").read_text()
        checks = (ROOT / ".github" / "workflows" / "ci.yaml").read_text()
        asked = f'node-version: "{major}"'
        uses = [
            line.split("uses: ", 1)[1]
            for line in checks.splitlines()
            if "uses: actions/setup-node@" in line
        ][0]
        for job, following in (
            ("build-deb", "build-deb-armhf"),
            ("build-deb-armhf", "build-rpm"),
            ("build-rpm", "build-container"),
        ):
            text = release.split(f"\n  {job}:", 1)[1].split(f"\n  {following}:", 1)[0]
            in_the_distribution = text.split("docker run", 1)[1]
            # In this order: the Node.js asked for, by the action the
            # checks use, then the page, then the package.
            node = text.index(f"uses: {uses}\n        with:\n          {asked}\n")
            page = text.index("        run: cd frontend && npm ci && npm run build\n")
            package = text.index("docker run")
            expect(node < page < package).to_equal(True)
            expect("npm" in in_the_distribution).to_equal(False)
            expect("nodejs" in in_the_distribution).to_equal(False)
            expect("test -f frontend/dist/index.html" in in_the_distribution).to_equal(
                True
            )
        expect("npm install" in release).to_equal(False)


FORK = "github.com/jpreculeau/mariner"
NOREPLY = "jpreculeau <jpreculeau@users.noreply.github.com>"


def _control_field(name: str) -> str:
    control = (ROOT / "dist" / "debian" / "control").read_text()
    lines = [line for line in control.splitlines() if line.startswith(f"{name}:")]
    return lines[0].split(":", 1)[1].strip()


# What each job of a workflow may do beyond reading the repository.
_JOBS_THAT_WRITE = {
    "build-container": {"contents": "read", "packages": "write"},
    "release": {"contents": "write"},
}


class PackageIdentityTest(TestCase):
    """The packages of this fork are its own: they are installed from the
    file of its releases, and name nothing that is kept in the repository
    of somebody else."""

    def _text_of(self, folder: str) -> dict[pathlib.Path, str]:
        return {
            path: path.read_text(errors="ignore")
            for path in (ROOT / folder).rglob("*")
            if path.is_file()
        }

    def test_nothing_shipped_or_built_points_to_the_other_repository(self) -> None:
        # Whoever follows the files that make the packages would install
        # the original's package, and the keyring it asks for lives only
        # in its repository. The one place the name stays is the sentence
        # that tells a former user how to remove it, in the documents.
        forbidden = (
            "packages.alejandro.md",
            "alejandro-md-keyring",
            "alejandro-md-release",
        )
        for folder in ("dist", ".github"):
            for path, text in self._text_of(folder).items():
                for name in forbidden:
                    expect((str(path), name in text)).to_equal((str(path), False))
        documents = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.rst"))]
        for path in documents:
            text = path.read_text().replace("apt purge alejandro-md-keyring", "")
            for name in forbidden:
                expect((str(path), name in text)).to_equal((str(path), False))

    def test_the_packages_ask_for_nothing_from_that_repository(self) -> None:
        # A package that depends on one only the original's repository has
        # cannot be installed from the file alone.
        depends = _control_field("Depends")
        expect("alejandro" in depends.lower()).to_equal(False)
        spec = (ROOT / "dist" / "rpm" / "mariner3d.spec").read_text()
        requires = [x for x in spec.splitlines() if x.startswith("Requires:")]
        expect(len(requires) > 3).to_equal(True)
        expect(any("alejandro" in line.lower() for line in requires)).to_equal(False)

    def test_the_packages_and_their_units_name_this_fork(self) -> None:
        # What a user reads in `apt show`, `rpm -qi` or `systemctl status`
        # is where to look for the program and for help.
        expect(FORK in _control_field("Homepage")).to_equal(True)
        expect(_control_field("Maintainer")).to_equal(NOREPLY)
        spec = (ROOT / "dist" / "rpm" / "mariner3d.spec").read_text()
        urls = [x for x in spec.splitlines() if x.startswith("URL:")]
        expect(len(urls)).to_equal(1)
        expect(FORK in urls[0]).to_equal(True)
        units = [
            *(ROOT / "dist").rglob("*.service"),
        ]
        expect(len(units) >= 4).to_equal(True)
        for unit in units:
            documented = [
                line
                for line in unit.read_text().splitlines()
                if line.startswith("Documentation=")
            ]
            expect((str(unit), len(documented))).to_equal((str(unit), 1))
            expect((str(unit), FORK in documented[0])).to_equal((str(unit), True))

    def test_the_first_entry_of_the_changelog_is_the_forks(self) -> None:
        # The line is read by dpkg-buildpackage; the version of it is
        # replaced when a release is built, so what counts is its shape,
        # and who signs the entry being who the control file names.
        import re

        lines = (ROOT / "dist" / "debian" / "changelog").read_text().splitlines()
        header = re.fullmatch(r"mariner3d \((\S+)\) (\w+); urgency=\w+", lines[0])
        expect(header is not None).to_equal(True)
        assert header is not None
        # Above every version of the original, whose last is 1.1.0: apt
        # takes the package of this fork for the newer one.
        numbers = re.match(r"(\d+)\.(\d+)\.(\d+)", header.group(1))
        assert numbers is not None
        expect(tuple(int(n) for n in numbers.groups()) > (1, 1, 0)).to_equal(True)
        # Nothing the rules cut the version at.
        expect("+" in header.group(1)).to_equal(False)
        signature = [line for line in lines if line.startswith(" -- ")][0]
        maintainer = re.fullmatch(r" -- (.+?)  (.+)", signature)
        assert maintainer is not None
        expect(maintainer.group(1)).to_equal(_control_field("Maintainer"))
        # A date dpkg accepts.
        from email.utils import parsedate_to_datetime

        parsedate_to_datetime(maintainer.group(2))
        # The entries of the original's history are kept below.
        expect("mariner3d (0.3.1-1)" in "\n".join(lines)).to_equal(True)

    def test_a_workflow_can_only_read_unless_a_job_asks_for_more(self) -> None:
        # What every job holds is what a compromised step could use. A
        # job that writes a release or an image says so itself.
        import yaml

        workflows = sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))
        expect(len(workflows) >= 2).to_equal(True)
        for workflow in workflows:
            text = workflow.read_text()
            document = yaml.safe_load(text)
            # Said, not left to the default of the repository's settings.
            expect((workflow.name, "permissions" in document)).to_equal(
                (workflow.name, True)
            )
            granted = document.get("permissions", {})
            expect((workflow.name, isinstance(granted, dict))).to_equal(
                (workflow.name, True)
            )
            for scope, level in granted.items():
                expect((workflow.name, scope, level in ("read", "none"))).to_equal(
                    (workflow.name, scope, True)
                )
            # And a job holds no more than what it is known to use.
            for name, job in document["jobs"].items():
                expect((workflow.name, name, job.get("permissions", {}))).to_equal(
                    (workflow.name, name, _JOBS_THAT_WRITE.get(name, {}))
                )
            # Nothing that asks another repository to publish.
            expect("DISPATCH" in text).to_equal(False)

    def test_a_release_pushes_the_image_under_this_repository_only(self) -> None:
        # The registry of the place the code is in takes the workflow's
        # own token; any other would need an account and a secret this
        # repository does not have, and the release would stop there.
        release = (ROOT / ".github" / "workflows" / "release.yaml").read_text()
        job = release.split("\n  build-container:", 1)[1].split("\n  release:", 1)[0]
        listed = job.split("images: |\n", 1)[1].split("tags:", 1)[0]
        images = [line.strip() for line in listed.splitlines() if line.strip()]
        expect(images).to_equal(["ghcr.io/${{ github.repository }}"])
        expect("DOCKERHUB" in release).to_equal(False)

    def test_the_install_instructions_use_the_downloaded_file(self) -> None:
        # Installing from a file needs no repository, key or source line
        # added to the computer.
        for path in (ROOT / "docs" / "software-setup.rst", ROOT / "README.md"):
            text = path.read_text()
            expect((path.name, "sudo apt install ./deb-" in text)).to_equal(
                (path.name, True)
            )
            for gone in ("apt-key", "signed-by", "sources.list", "| sudo", "|sudo"):
                expect((path.name, gone in text.lower())).to_equal((path.name, False))

    def test_who_had_the_original_keeps_their_settings(self) -> None:
        # The original package depends on its repository's keyring:
        # removing the keyring while it is installed removes the package
        # with it, and a purge takes the settings in /etc/mariner along.
        # Once this fork's package has taken its place, nothing depends
        # on the keyring any more.
        for path in (ROOT / "docs" / "software-setup.rst", ROOT / "README.md"):
            text = " ".join(path.read_text().split())
            start = text.index("original package")
            end = text.index("apt purge alejandro-md-keyring", start)
            told = text[start:end]
            expect((path.name, "once this one is installed" in told.lower())).to_equal(
                (path.name, True)
            )
            expect((path.name, "first" in told.lower())).to_equal((path.name, False))
