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
