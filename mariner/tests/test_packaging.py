import configparser
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import tempfile
import tomllib
from typing import Any, Dict, List, Mapping, Optional
from unittest import TestCase

from pyexpect import expect

from mariner.server import EXIT_PORT_TAKEN

ROOT: pathlib.Path = pathlib.Path(__file__).parent.parent.parent
# A profile, where a package has it.
PROFILE = "opt/venvs/meepearl/lib/python3.13/site-packages/meepearl/profiles/x.toml"
UNITS: List[pathlib.Path] = [
    ROOT / "dist" / "debian" / "meepearl.service",
    ROOT / "dist" / "rpm" / "meepearl.service",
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
        expect(service["StateDirectory"]).to_equal("meepearl")
        expect(service["StateDirectoryMode"]).to_equal("0700")
        expect(service["CacheDirectory"]).to_equal("meepearl")
        expect(service["CacheDirectoryMode"]).to_equal("0700")

    def test_no_right_or_call_it_has_no_use_for_is_left_to_it(self) -> None:
        service = _service(UNITS[0])
        # Only what files.is_closed needs for a file of another account.
        expect(service["CapabilityBoundingSet"]).to_equal("CAP_LEASE")
        expect(service["AmbientCapabilities"]).to_equal("CAP_LEASE")
        expect(service["SystemCallFilter"]).to_equal("@system-service")
        # A call that is not let through is refused, not the end of Meepearl.
        expect(service["SystemCallErrorNumber"]).to_equal("EPERM")
        # The way to Home Assistant and to the printer, to the login manager,
        # and the question of which addresses this computer has.
        expect(service["RestrictAddressFamilies"].split()).to_equal(
            ["AF_UNIX", "AF_INET", "AF_INET6", "AF_NETLINK"]
        )
        # Either would take the serial port away: ProtectClock lists one
        # device that may be used, and all the others are then shut.
        for harmful in ("ProtectClock", "PrivateDevices", "DevicePolicy"):
            expect((harmful, harmful in service)).to_equal((harmful, False))

    def test_it_is_started_again_when_it_stops(self) -> None:
        # Also how it is restarted from the page, after a change of
        # settings: it stops, and is started again.
        service = _service(UNITS[0])
        expect(service["Restart"]).to_equal("always")

    def test_it_is_not_started_again_when_a_port_is_in_use(self) -> None:
        # Restarting does not free a port: it would only repeat the same
        # line in the log every few seconds.
        for unit in UNITS:
            service = _service(unit)
            expect(service["RestartPreventExitStatus"]).to_equal(str(EXIT_PORT_TAKEN))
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
        expect(service["User"]).to_equal("meepearl")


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
    wherever Meepearl is installed from, the command comes with it."""

    def test_the_debian_package_asks_for_it(self) -> None:
        control = (ROOT / "dist" / "debian" / "control").read_text()
        depends = [line for line in control.splitlines() if line.startswith("Depends")]
        expect("openssl" in depends[0]).to_equal(True)

    def test_the_rpm_package_asks_for_it(self) -> None:
        spec = (ROOT / "dist" / "rpm" / "meepearl.spec").read_text()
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

    def _assert_page_then_package(self, text: str, in_the_distribution: str) -> None:
        # In this order: the Node.js asked for, by the action the checks
        # use, then the page, then the package; and nothing of Node.js
        # in the distribution the package is made in.
        major = self._node_asked_for()
        checks = (ROOT / ".github" / "workflows" / "ci.yaml").read_text()
        asked = f'node-version: "{major}"'
        uses = [
            line.split("uses: ", 1)[1]
            for line in checks.splitlines()
            if "uses: actions/setup-node@" in line
        ][0]
        node = text.index(f"uses: {uses}\n        with:\n          {asked}\n")
        page = text.index("        run: cd frontend && npm ci && npm run build\n")
        package = text.index("docker run")
        expect(node < page < package).to_equal(True)
        expect("npm" in in_the_distribution).to_equal(False)
        expect("nodejs" in in_the_distribution).to_equal(False)

    def test_a_release_builds_the_page_before_the_packages(self) -> None:
        # Once, with that Node.js and as the lock has the packages; the
        # distribution's own is not asked for, and each package checks
        # the page is there before it is made.
        release = (ROOT / ".github" / "workflows" / "release.yaml").read_text()
        for job, following in (
            ("build-deb-armhf", "build-rpm"),
            ("build-rpm", "components"),
        ):
            text = release.split(f"\n  {job}:", 1)[1].split(f"\n  {following}:", 1)[0]
            in_the_distribution = text.split("docker run", 1)[1]
            self._assert_page_then_package(text, in_the_distribution)
            expect("test -f frontend/dist/index.html" in in_the_distribution).to_equal(
                True
            )
        expect("npm install" in release).to_equal(False)

    def test_the_debian_package_is_made_after_the_page_by_the_shared_workflow(
        self,
    ) -> None:
        # The .deb of a release and of a build on demand are made by one
        # workflow, which holds this order; the script it runs in the
        # distribution checks the page is there, as the others do.
        workflow = (ROOT / ".github" / "workflows" / "build-deb.yaml").read_text()
        in_the_distribution = workflow.split("docker run", 1)[1]
        self._assert_page_then_package(workflow, in_the_distribution)
        script = (ROOT / "dist" / "build-deb.sh").read_text()
        expect("test -f frontend/dist/index.html" in script).to_equal(True)
        # The release goes through it, for each codename and architecture,
        # and no longer has a copy of the steps.
        release = (ROOT / ".github" / "workflows" / "release.yaml").read_text()
        job = release.split("\n  build-deb:", 1)[1].split("\n  build-deb-armhf:", 1)[0]
        expect("uses: ./.github/workflows/build-deb.yaml" in job).to_equal(True)
        expect("docker run" in job).to_equal(False)


FORK = "github.com/jpreculeau/meepearl"
NOREPLY = "jpreculeau <jpreculeau@users.noreply.github.com>"


def _control_field(name: str) -> str:
    control = (ROOT / "dist" / "debian" / "control").read_text()
    lines = [line for line in control.splitlines() if line.startswith(f"{name}:")]
    return lines[0].split(":", 1)[1].strip()


# What each job of a workflow may do beyond reading the repository.
_JOBS_THAT_WRITE = {
    "build-container": {"contents": "read", "packages": "write"},
    # Creates the draft, and attests where its files come from.
    "release": {"contents": "write", "id-token": "write", "attestations": "write"},
    # Publishes the documentation: the page, and the token that proves to
    # the host of the pages whose workflow asks.
    "deploy-pages": {"pages": "write", "id-token": "write"},
    # The one that builds it reads the repository, which the workflow's own
    # permissions, empty, no longer give.
    "build-pages": {"contents": "read"},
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
        spec = (ROOT / "dist" / "rpm" / "meepearl.spec").read_text()
        requires = [x for x in spec.splitlines() if x.startswith("Requires:")]
        expect(len(requires) > 3).to_equal(True)
        expect(any("alejandro" in line.lower() for line in requires)).to_equal(False)

    def test_the_packages_and_their_units_name_this_fork(self) -> None:
        # What a user reads in `apt show`, `rpm -qi` or `systemctl status`
        # is where to look for the program and for help.
        expect(FORK in _control_field("Homepage")).to_equal(True)
        expect(_control_field("Maintainer")).to_equal(NOREPLY)
        spec = (ROOT / "dist" / "rpm" / "meepearl.spec").read_text()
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
        header = re.fullmatch(r"meepearl \((\S+)\) (\w+); urgency=\w+", lines[0])
        expect(header is not None).to_equal(True)
        assert header is not None
        # Above every version of the original, whose last is 1.1.0: apt
        # takes the package of this fork for the newer one.
        numbers = re.match(r"(\d+)\.(\d+)\.(\d+)", header.group(1))
        assert numbers is not None
        read = header.group(1)
        above = tuple(int(n) for n in numbers.groups()) > (1, 1, 0)
        expect((read, above)).to_equal((read, True))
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
        release = _workflow("release.yaml")
        job = _workflow("publish-image.yaml").split("\n  build-container:", 1)[1]
        listed = job.split("images: |\n", 1)[1].split("tags:", 1)[0]
        images = [line.strip() for line in listed.splitlines() if line.strip()]
        expect(images).to_equal(["ghcr.io/${{ github.repository }}"])
        expect("DOCKERHUB" in release + job).to_equal(False)
        # Once the owner publishes the version, not when it is a draft.
        expect("docker/build-push-action" in release).to_equal(False)
        expect(
            "  release:\n    types: [published]\n" in _workflow("publish-image.yaml")
        ).to_equal(True)

    def test_the_install_instructions_use_the_downloaded_file(self) -> None:
        # Installing from a file needs no repository, key or source line
        # added to the computer.
        for path in (ROOT / "docs" / "install.rst", ROOT / "README.md"):
            text = path.read_text()
            expect((path.name, "sudo apt install ./meepearl_" in text)).to_equal(
                (path.name, True)
            )
            for gone in ("apt-key", "signed-by", "sources.list", "| sudo", "|sudo"):
                expect((path.name, gone in text.lower())).to_equal((path.name, False))


WORKFLOWS: pathlib.Path = ROOT / ".github" / "workflows"
SCRIPT: pathlib.Path = ROOT / "dist" / "build-deb.sh"


def _workflow(name: str) -> str:
    return (WORKFLOWS / name).read_text()


def _job(text: str, job: str, following: str) -> str:
    return text.split(f"\n  {job}:", 1)[1].split(f"\n  {following}:", 1)[0]


class BuildScriptTest(TestCase):
    """One script makes the Debian package, for a release and for a build
    asked for on a branch, so the two cannot come apart."""

    def test_a_release_and_a_build_on_demand_both_make_the_package_by_it(self) -> None:
        release = _workflow("release.yaml")
        on_demand = _workflow("build-deb-on-demand.yaml")
        shared = _workflow("build-deb.yaml")
        expect(release.count("uses: ./.github/workflows/build-deb.yaml")).to_equal(1)
        # Two builds on demand: the one tried on the Pi and the one that
        # is installed in a container to see that it can be.
        expect(on_demand.count("uses: ./.github/workflows/build-deb.yaml")).to_equal(2)
        expect(shared.count("bash dist/build-deb.sh")).to_equal(1)

    def test_no_workflow_makes_a_package_by_a_command_of_its_own(self) -> None:
        # The armhf package is the one exception: it is made on Raspbian,
        # in an emulated Pi Zero, which the script (made for the Debian
        # image) does not do. Everything else goes through the script.
        for workflow in sorted(WORKFLOWS.glob("*.y*ml")):
            text = workflow.read_text()
            if workflow.name == "release.yaml":
                text = text.replace(_job(text, "build-deb-armhf", "build-rpm"), "")
            expect((workflow.name, "dpkg-buildpackage" in text)).to_equal(
                (workflow.name, False)
            )
        expect("dpkg-buildpackage" in SCRIPT.read_text()).to_equal(True)

    def test_nothing_is_published_before_every_check_has_passed(self) -> None:
        import yaml

        # The checks of a change, on the commit of the tag.
        jobs = yaml.safe_load(_workflow("release.yaml"))["jobs"]
        image = yaml.safe_load(_workflow("publish-image.yaml"))["jobs"]
        for workflow in (jobs, image):
            expect(workflow["checks"]["uses"]).to_equal("./.github/workflows/ci.yaml")
        jobs["build-container"] = image["build-container"]
        checks = yaml.safe_load(_workflow("ci.yaml"))
        # PyYAML reads the key `on` as True.
        expect("workflow_call" in checks.get("on", checks.get(True))).to_equal(True)
        publish = [
            name
            for name, job in jobs.items()
            if "write" in job.get("permissions", {}).values()
        ]
        expect(sorted(publish)).to_equal(["build-container", "release"])
        for name in publish:
            expect((name, "checks" in jobs[name]["needs"])).to_equal((name, True))

    def test_a_release_waits_for_its_list_to_be_signed(self) -> None:
        # By its owner, on another computer: until then nobody is given it.
        release = _workflow("release.yaml").split("\n  release:\n", 1)[1]
        made = release.index("dist/make-update-list")
        attested = release.index("actions/attest-build-provenance@")
        drafted = release.index("draft: true")
        expect(made < attested < drafted).to_equal(True)

    def test_the_armhf_package_is_checked_as_the_others_are(self) -> None:
        armhf = _job(_workflow("release.yaml"), "build-deb-armhf", "build-rpm")
        made, checked = armhf.rsplit("source dist/build-deb.sh --lib", 1)
        expect("dpkg-buildpackage" in made).to_equal(True)
        for check in ("check_contents", "check_scripts", "check_dependencies"):
            expect((check, f'{check} "$deb"' in checked)).to_equal((check, True))

    def test_a_build_on_demand_publishes_nothing(self) -> None:
        import yaml

        text = _workflow("build-deb-on-demand.yaml")
        document = yaml.safe_load(text)
        # PyYAML reads the key `on` as True.
        triggers = document.get("on", document.get(True))
        expect(sorted(triggers)).to_equal(["push", "workflow_dispatch"])
        expect("tags" in triggers["push"]).to_equal(False)
        expect(triggers["push"]["branches"]).to_equal(["build-deb/**"])
        expect(document["permissions"]).to_equal({"contents": "read"})
        for job in document["jobs"].values():
            expect("permissions" in job).to_equal(False)
        for forbidden in (
            "secrets.",
            "gh release",
            "action-gh-release",
            "contents: write",
            "packages: write",
            "tags:",
        ):
            expect((forbidden, forbidden in text)).to_equal((forbidden, False))
        # A new push to the same branch replaces the build in progress.
        expect(document["concurrency"]["cancel-in-progress"]).to_equal(True)

    def test_what_a_build_leaves_behind_is_kept_for_a_short_while(self) -> None:
        import yaml

        shared = yaml.safe_load(_workflow("build-deb.yaml"))
        triggers = shared.get("on", shared.get(True))
        asked = triggers["workflow_call"]["inputs"]["retention-days"]
        expect(asked["default"] <= 14).to_equal(True)
        uploads = [
            step
            for step in shared["jobs"]["build"]["steps"]
            if str(step.get("uses", "")).startswith("actions/upload-artifact@")
        ]
        expect(len(uploads)).to_equal(1)
        expect(uploads[0]["with"]["retention-days"]).to_equal(
            "${{ inputs.retention-days }}"
        )
        expect(uploads[0]["with"]["if-no-files-found"]).to_equal("error")
        on_demand = yaml.safe_load(_workflow("build-deb-on-demand.yaml"))
        for job in on_demand["jobs"].values():
            given = job.get("with", {}).get("retention-days", 1)
            expect(given <= 14).to_equal(True)

    def test_the_values_reach_the_script_as_variables_not_as_text(self) -> None:
        # A branch's name or an input put into the text of a command is
        # run by the shell; the script is also given the three by `env:`.
        shared = _workflow("build-deb.yaml")
        run = shared.split("docker run", 1)[1].split("- name:", 1)[0]
        expect('bash dist/build-deb.sh "$CODENAME" "$ARCH" "$VERSION"' in run).to_equal(
            True
        )
        expect("${{" in run).to_equal(False)
        expect("env:\n          CODENAME: ${{ inputs.codename }}" in shared).to_equal(
            True
        )

    def test_the_workflows_of_the_build_are_among_those_whose_actions_are_pinned(
        self,
    ) -> None:
        # WorkflowsTest reads every file of the folder; this keeps the new
        # ones among them, each with an action of its own to be read.
        names = {path.name for path in WORKFLOWS.glob("*.y*ml")}
        expect({"build-deb.yaml", "build-deb-on-demand.yaml"} <= names).to_equal(True)
        expect("uses: actions/checkout@" in _workflow("build-deb.yaml")).to_equal(True)
        expect(
            "uses: actions/upload-artifact@" in _workflow("build-deb.yaml")
        ).to_equal(True)

    def test_the_package_is_installed_in_a_clean_container_to_see_it_works(
        self,
    ) -> None:
        text = _workflow("build-deb-on-demand.yaml")
        smoke = text.split("image: debian:trixie", 1)[1]
        for command in (
            "apt-get install -y ./meepearl_",
            "id meepearl",
            "test -f /etc/meepearl/config.toml",
            "test -f /opt/venvs/meepearl/dist/index.html",
            "/opt/venvs/meepearl/bin/python -c",
        ):
            expect((command, command in smoke)).to_equal((command, True))

    def test_a_new_installation_in_the_container_starts_nothing_and_keeps_choices(  # noqa: E501
        self,
    ) -> None:
        import yaml

        steps = yaml.safe_load(_workflow("build-deb-on-demand.yaml"))["jobs"][
            "smoke-install"
        ]["steps"]
        names = [step.get("name") for step in steps]
        run = {step.get("name"): step.get("run", "") for step in steps}
        wants = "/etc/systemd/system/multi-user.target.wants/meepearl.service"
        installed = names.index("Install it")
        in_order = [
            ("Meepearl is not enabled by a new installation", f"test ! -e {wants}"),
            ("Meepearl has no state folder yet", "test ! -e /var/lib/meepearl"),
            (
                "The account of the service is a system account",
                'test "$(id -u meepearl)" -lt 1000',
            ),
            (
                "The links of the units are shown",
                "ls -la /etc/systemd/system/*.wants/ 2>/dev/null || true",
            ),
            (
                "The set-up script says what it would do for the password",
                "meepearl-setup-pi --dry-run --only password",
            ),
            (
                "The units of the renewal are there and not enabled",
                "test -x /usr/lib/meepearl/acme-certificate",
            ),
            (
                "The certificate part asks for the password first",
                "meepearl-setup-pi --dry-run --only certificate --domain "
                "printer.example.org",
            ),
            (
                "Nothing of the certificate was made",
                "test ! -e /etc/apt/sources.list.d/meepearl-backports.sources",
            ),
            (
                "The program and the units of the firewall are there",
                "test -x /usr/lib/meepearl/firewall-load",
            ),
            (
                "The firewall is not enabled by a new installation",
                "test ! -e /etc/systemd/system/multi-user.target.wants/"
                "meepearl-firewall.service",
            ),
            (
                "The rules of the firewall are made by the program of the package",
                "/opt/venvs/meepearl/bin/python -I -m mariner.firewall rules",
            ),
            (
                "An installation over an enabled Meepearl keeps it enabled",
                f"ln -s /usr/lib/systemd/system/meepearl.service {wants}",
            ),
            (
                "An installation over a Meepearl its owner disabled keeps it disabled",
                f"rm -f {wants}",
            ),
            (
                "An update is made, undone and taken up again",
                "python3 .github/check-update ./meepearl_*.deb",
            ),
            (
                "A purge takes away the settings and the shared folder",
                "apt-get purge -y meepearl",
            ),
        ]
        last = installed
        for name, command in in_order:
            expect((name, name in names)).to_equal((name, True))
            expect((name, names.index(name) > last)).to_equal((name, True))
            last = names.index(name)
            expect((name, command in run[name])).to_equal((name, True))
        for name in (in_order[11][0], in_order[12][0]):
            expect(
                (name, "apt-get install -y --reinstall ./meepearl_*.deb" in run[name])
            ).to_equal((name, True))
        expect(f"test -L {wants}" in run[in_order[11][0]]).to_equal(True)
        expect(f"test ! -e {wants}" in run[in_order[12][0]]).to_equal(True)
        # Nothing is asked and nothing is made: no terminal in the container,
        # and the script has to say what it would do all the same.
        script = run[in_order[4][0]]
        for text in (
            "set -euo pipefail",
            "| tee /dev/stderr",
            "| grep -F '[dry-run] meepearl set-password'",
        ):
            expect((text, text in script)).to_equal((text, True))
        # The renewal: its two units are shipped and left alone, and the
        # program is there to run.
        units = run[in_order[5][0]]
        for text in (
            "test -f /usr/lib/systemd/system/meepearl-acme-renew.service",
            "test -f /usr/lib/systemd/system/meepearl-acme-renew.timer",
            "test ! -e /etc/systemd/system/timers.target.wants/"
            "meepearl-acme-renew.timer",
            "test -x /usr/lib/meepearl/acme-certificate",
        ):
            expect((text, text in units)).to_equal((text, True))
        # Asked for the certificate before any password: the answer is a
        # refusal with status 1 and its words (a different status or a missing
        # message fails the step).
        asks = run[in_order[6][0]]
        for text in (
            "set -euo pipefail",
            "status=0",
            "meepearl-setup-pi --dry-run --only certificate --domain "
            "printer.example.org >/tmp/out 2>&1 || status=$?",
            "cat /tmp/out",
            'test "$status" -eq 1',
            'grep -F "Choose Meepearl\'s password first" /tmp/out',
        ):
            expect((text, text in asks)).to_equal((text, True))
        # The firewall: its program and its two units are shipped (the undo
        # unit is static: it has no link anywhere), and no unit is switched on
        # by the installation.
        shipped = run[in_order[8][0]]
        for text in (
            "set -euo pipefail",
            "test -x /usr/lib/meepearl/firewall-load",
            "test -f /usr/lib/systemd/system/meepearl-firewall.service",
            "test -f /usr/lib/systemd/system/meepearl-firewall-undo.service",
        ):
            expect((text, text in shipped)).to_equal((text, True))
        left = run[in_order[9][0]]
        for text in (
            "set -euo pipefail",
            "test ! -e /etc/systemd/system/multi-user.target.wants/"
            "meepearl-firewall.service",
            "test -z \"$(find /etc/systemd/system -name 'meepearl-firewall*' "
            '2>/dev/null)"',
        ):
            expect((text, text in left)).to_equal((text, True))
        # The rules are made by the interpreter and the module of the package;
        # when it cannot, the step shows what it said and fails.
        made = run[in_order[10][0]]
        for text in (
            "set -euo pipefail",
            "cd /",
            "status=0",
            "/opt/venvs/meepearl/bin/python -I -m mariner.firewall rules "
            ">/tmp/firewall-rules 2>&1 || status=$?",
            "cat /tmp/firewall-rules",
            'test "$status" -eq 0',
            "grep -F 'table inet meepearl' /tmp/firewall-rules",
        ):
            expect((text, text in made)).to_equal((text, True))
        expect(
            made.index("cat /tmp/firewall-rules") < made.index('test "$status" -eq 0')
        ).to_equal(True)
        # Nothing was made by that.
        none = run[in_order[7][0]]
        for text in (
            "test ! -e /etc/meepearl-acme",
            "test ! -e /var/lib/meepearl-acme",
            "test ! -e /etc/meepearl/tls",
            "test ! -e /etc/apt/sources.list.d/meepearl-backports.sources",
        ):
            expect((text, text in none)).to_equal((text, True))

    def test_the_two_packages_of_a_build_on_demand_have_names_of_their_own(
        self,
    ) -> None:
        # Asked for trixie and amd64, the package for the user and the one
        # installed as a test would be the same build under the same
        # name, and a run refuses a second file under a name it has.
        import yaml

        jobs = yaml.safe_load(_workflow("build-deb-on-demand.yaml"))["jobs"]
        expect(jobs["for-the-pi"]["with"].get("artifact-suffix", "")).to_equal("")
        expect(jobs["install-test"]["with"]["artifact-suffix"]).to_equal("-tried")
        checkout, fetched = jobs["smoke-install"]["steps"][:2]
        # It empties the folder that the package is then put in.
        expect(checkout["name"]).to_equal("Checkout")
        download = fetched["with"]["name"]
        expect(download).to_equal("meepearl-trixie-amd64-tried")
        shared = _workflow("build-deb.yaml")
        expect(
            "name: meepearl-${{ inputs.codename }}-${{ inputs.arch }}"
            "${{ inputs.artifact-suffix }}\n" in shared
        ).to_equal(True)

    def test_a_built_package_is_loaded_with_what_it_has(self) -> None:
        # The check that the program loads may only name what the program
        # is installed with. lxml comes with the tool that runs the tests,
        # not with Meepearl: a check asking for it fails on a good package.
        import tomllib

        project = tomllib.loads((ROOT / "pyproject.toml").read_text())
        runtime = {name.lower() for name in project["tool"]["poetry"]["dependencies"]}
        expect("lxml" in runtime).to_equal(False)
        for name in ("build-deb-on-demand.yaml", "release.yaml"):
            text = _workflow(name)
            expect((name, "import mariner.server, mariner.cli" in text)).to_equal(
                (name, True)
            )
            expect((name, "lxml" in text)).to_equal((name, False))
        # The package for the first models is made by steps of its own:
        # what it asks of Python is looked at there too.
        expect('Depends | grep -F "python3 (>="' in _workflow("release.yaml")).to_equal(
            True
        )

    def test_the_script_is_a_script_that_can_be_run(self) -> None:
        expect(os.access(SCRIPT, os.X_OK)).to_equal(True)
        done = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True)
        expect(done.returncode).to_equal(0)
        expect(SCRIPT.read_text().startswith("#!/usr/bin/env bash\n")).to_equal(True)
        expect("set -euo pipefail" in SCRIPT.read_text()).to_equal(True)
        # Nothing of GitHub's is in it: it must run as well by hand.
        expect("${{" in SCRIPT.read_text()).to_equal(False)

    def test_the_script_is_clean_for_shellcheck_where_that_is_installed(self) -> None:
        checker = shutil.which("shellcheck")
        if checker is None:
            self.skipTest("shellcheck is not installed")
        done = subprocess.run([checker, str(SCRIPT)], capture_output=True, text=True)
        expect((done.stdout, done.returncode)).to_equal(("", 0))

    def test_it_looks_for_what_the_package_is_made_to_install(self) -> None:
        # The names it checks the package for are those the files that
        # make the package give; one changed without the other would
        # fail every build, or check nothing.
        debian = ROOT / "dist" / "debian"
        installed = (debian / "meepearl.install").read_text()
        expect("../config.toml etc/meepearl/" in installed).to_equal(True)
        expect("scripts/meepearl-setup-pi usr/sbin/" in installed).to_equal(True)
        expect("../frontend/dist/ opt/venvs/meepearl" in installed).to_equal(True)
        script = SCRIPT.read_text()
        for name in (
            "./etc/meepearl/config.toml",
            "./opt/venvs/meepearl/dist/index.html",
            "./opt/venvs/meepearl/dist/guide/en/contents.json",
            "./opt/venvs/meepearl/dist/guide/fr/contents.json",
            "./usr/sbin/meepearl-setup-pi",
            "meepearl.service",
        ):
            expect((name, name.replace(".", "\\.") in script)).to_equal((name, True))

    def _run(self, *arguments: str) -> tuple[int, str, str]:
        # With only stubs to run, each of which writes down that it was
        # called: a script that did anything before it had checked its
        # arguments would show it here, and nothing real is touched.
        bash = shutil.which("bash")
        assert bash is not None
        with tempfile.TemporaryDirectory() as folder:
            top = pathlib.Path(folder)
            stubs = top / "stubs"
            stubs.mkdir()
            calls = top / "calls"
            for name in ("apt-get", "curl", "poetry", "dpkg-buildpackage", "sed"):
                stub = stubs / name
                stub.write_text(f'#!/bin/sh\necho "{name} $*" >> "{calls}"\nexit 0\n')
                stub.chmod(0o755)
            for name in ("env", "grep", "dirname", "basename", "cat"):
                found = shutil.which(name)
                assert found is not None
                (stubs / name).symlink_to(found)
            (stubs / "bash").symlink_to(bash)
            work = top / "work"
            work.mkdir()
            done = subprocess.run(
                [bash, str(SCRIPT), *arguments],
                cwd=work,
                env={"PATH": str(stubs), "HOME": str(top)},
                capture_output=True,
                text=True,
            )
            recorded = calls.read_text() if calls.exists() else ""
            return done.returncode, done.stderr, recorded

    def test_it_refuses_what_it_was_not_made_for_before_doing_anything(self) -> None:
        for arguments in (
            ("bullseye", "arm64", "1.0"),
            ("trixie", "mips", "1.0"),
            ("trixie", "arm64", "1.0; rm -rf x"),
            ("trixie", "arm64", "v1.0"),
            ("trixie", "arm64", "0.9"),
            # Shapes the rules or Poetry would spell another way, found
            # out only once the build is well under way.
            ("trixie", "arm64", "2.0.0+local"),
            ("trixie", "arm64", "2.0.0~rc1"),
            ("trixie", "arm64", "2.0.0'$(id)'"),
            ("trixie", "arm64", "2.0"),
            ("trixie", "arm64"),
            ("trixie",),
            (),
        ):
            code, error, recorded = self._run(*arguments)
            expect((arguments, code)).to_equal((arguments, 2))
            expect((arguments, error != "")).to_equal((arguments, True))
            expect((arguments, recorded)).to_equal((arguments, ""))

    def test_a_release_checks_its_version_before_making_anything(self) -> None:
        # Before any of its packages is made: the rpm,
        # the first models' package and the image carry the same version.
        import yaml

        release = yaml.safe_load(
            (ROOT / ".github" / "workflows" / "release.yaml").read_text()
        )
        asked = " ".join(
            step.get("run", "") for step in release["jobs"]["version"]["steps"]
        )
        # With the whole check of the script, shape included: the other
        # jobs write this version into the commands they run.
        expect('validate_arguments trixie arm64 "$VERSION"' in asked).to_equal(True)
        for name, job in release["jobs"].items():
            if name.startswith("build-"):
                needs = job.get("needs", [])
                needs = [needs] if isinstance(needs, str) else needs
                expect((name, "version" in needs)).to_equal((name, True))

    def test_the_package_asks_for_what_its_own_script_runs(self) -> None:
        # The script run at installation makes the account with adduser,
        # which a small system does not always have.
        expect("adduser" in _control_field("Depends").split(", ")).to_equal(True)
        # And the program runs on the system's Python, the very minor
        # version it was built with: the folder the package installs only
        # links to it. The rules fill in which, so that a package of one
        # Debian release is refused by another instead of installing and
        # not starting. No bare python3 would say that.
        asked = _control_field("Depends").split(", ")
        expect("${python:Depends}" in asked).to_equal(True)
        expect("python3" in asked).to_equal(False)

    def _python_version(self, debian_version: str) -> str:
        done = subprocess.run(
            [
                "bash",
                "-c",
                f'source "{SCRIPT}" --lib; python_version "$1"',
                "bash",
                debian_version,
            ],
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        expect((debian_version, done.returncode)).to_equal((debian_version, 0))
        return done.stdout.strip()

    def test_a_development_version_is_spelled_as_python_wants_it(self) -> None:
        # Debian sorts `~` below the release (2.0.0~dev42 comes before
        # 2.0.0); Poetry takes only what PEP 440 allows, and writes the
        # file of the sdist under that name, which the rules then unpack.
        expect(self._python_version("2.0.0~dev42")).to_equal("2.0.0.dev42")
        expect(self._python_version("2.0.0")).to_equal("2.0.0")
        expect(self._python_version("1.2.3")).to_equal("1.2.3")

    def test_the_image_is_made_with_the_tools_the_packages_are_made_with(self) -> None:
        image = (ROOT / "Dockerfile").read_text()
        for tool, variable in (
            ("poetry", "POETRY_VERSION"),
            ("poetry-plugin-export", "POETRY_EXPORT_VERSION"),
        ):
            pinned = re.search(rf"^{variable}=(\S+)$", SCRIPT.read_text(), re.M)
            assert pinned is not None
            expect((tool, f" {tool}=={pinned[1]}" in image)).to_equal((tool, True))

    def test_nothing_is_built_with_the_last_poetry_there_is(self) -> None:
        release = (ROOT / ".github" / "workflows" / "release.yaml").read_text()
        for text in (release, SCRIPT.read_text()):
            expect("install.python-poetry.org" in text).to_equal(False)
            expect("poetry self add" in text).to_equal(False)
        # The fingerprints of the lock go with the versions, but for ARMv6.
        expect("--without-hashes" in SCRIPT.read_text()).to_equal(False)
        expect(release.count("--without-hashes")).to_equal(1)

    def test_the_rules_unpack_the_file_poetry_makes(self) -> None:
        # Poetry's file is meepearl-<python version>.tar.gz; the rules know
        # the Debian version, and spell it the same way.
        rules = (ROOT / "dist" / "debian" / "rules").read_text()
        expect("$(subst ~,.,$(DEB_UPSTREAM_VERSION))" in rules).to_equal(True)
        # Everywhere the file or its folder is named: the unpacking, the
        # copy of the pinned requirements, the folder the package is
        # made from.
        expect(rules.count("$(DEB_UPSTREAM_VERSION)")).to_equal(1)
        expect(rules.count("meepearl-$(PYTHON_VERSION)")).to_equal(3)
        expect('tar xvzf "meepearl-$(DEB_UPSTREAM_VERSION).tar.gz"' in rules).to_equal(
            False
        )


DEBIAN: pathlib.Path = ROOT / "dist" / "debian"
RULE_PLACE = "usr/share/polkit-1/rules.d/50-meepearl.rules"
UPDATE_RULE_PLACE = "usr/share/polkit-1/rules.d/50-meepearl-update.rules"
# What the renewal of the certificate adds to the package, by place.
ACME_PLACES = {
    "lib/systemd/system/meepearl-acme-renew.service": "",
    "usr/lib/systemd/system/meepearl-acme-renew.timer": "",
    "usr/lib/meepearl/acme-certificate": "",
}
# What the firewall adds to the package, by place.
FIREWALL_PLACES = {
    "lib/systemd/system/meepearl-firewall.service": "",
    "usr/lib/systemd/system/meepearl-firewall-undo.service": "",
    "usr/lib/meepearl/firewall-load": "",
}
# The line of the postrm that takes the firewall's table away on a removal.
NFT_LINE = (
    "if command -v nft >/dev/null 2>&1; then "
    "nft delete table inet meepearl 2>/dev/null || true; fi"
)


POSTRM_PURGE = [
    "rm -rf /etc/meepearl-acme /var/lib/meepearl-acme /etc/meepearl/tls",
    "rm -f /etc/meepearl/config.d/50-certificate.toml",
    "if [ -f /etc/apt/sources.list.d/meepearl-backports.sources ] &&",
    '[ "$(head -n 1 /etc/apt/sources.list.d/meepearl-backports.sources)" = '
    '"Types: deb" ] &&',
    "grep -qx 'Suites: trixie-backports' "
    "/etc/apt/sources.list.d/meepearl-backports.sources; then",
    "rm -f /etc/apt/sources.list.d/meepearl-backports.sources",
    "fi",
    "used=",
    "ours=",
    "if grep -qsxE '\\[meepearl\\]|# The account meepearl of Samba is that of"
    " the share\\.' /etc/samba/meepearl.conf &&",
    "! grep -qsxF '# The account meepearl of Samba was there before.'"
    " /etc/samba/meepearl.conf &&",
    "command -v smbpasswd >/dev/null 2>&1; then smbpasswd -x meepearl"
    " >/dev/null 2>&1 || true; fi",
    "if grep -qsxF '# Samba was not installed: this script is installing it.'"
    " /etc/samba/meepearl.conf; then",
    "ours=new",
    "elif grep -qsxF '[global]' /etc/samba/meepearl.conf &&",
    "grep -qsx 'include = /etc/samba/meepearl.conf' /etc/samba/smb.conf; then",
    "ours=closed",
    "fi",
    "if [ -e /etc/samba/meepearl.conf ]; then",
    "sed -i -e '/^\\[meepearl\\]$/,$d' -e '/^# The account meepearl of Samba /d'"
    " /etc/samba/meepearl.conf || true",
    "fi",
    'if [ -n "$ours" ] && command -v smbd >/dev/null 2>&1; then',
    "if shares=$(testparm -s /etc/samba/smb.conf 2>/dev/null </dev/null) &&",
    "! printf '%s\\n' \"$shares\" | grep '^\\[' | grep -qvixE"
    " '\\[(global|homes|printers|print\\$)\\]' &&",
    'accounts=$(pdbedit -L 2>/dev/null) && [ -z "$accounts" ]; then',
    "systemctl disable --now smbd.service >/dev/null 2>&1 || true",
    'elif [ "$ours" = closed ]; then',
    "used=yes",
    'echo "Samba goes on, since it has another use. What closes it to'
    " addresses that are not local is kept: /etc/samba/meepearl.conf and, if it is"
    ' there, /etc/systemd/system/smbd.service.d/meepearl.conf."',
    "else",
    'echo "Samba, which meepearl-setup-pi had installed, goes on, since it has'
    ' another use."',
    "fi",
    "fi",
    "if grep -qsx 'include = /etc/samba/meepearl.conf' /etc/samba/smb.conf &&"
    ' [ -z "$used" ]; then',
    "sed -i --follow-symlinks '\\#^include = /etc/samba/meepearl.conf$#d'"
    " /etc/samba/smb.conf || used=yes",
    "fi",
    "if [ -e /etc/samba/meepearl.conf ]; then",
    "if [ -d /run/systemd/system ]; then systemctl try-reload-or-restart"
    " smbd.service >/dev/null 2>&1 || true; fi",
    "if command -v smbcontrol >/dev/null 2>&1; then smbcontrol smbd"
    " close-share meepearl >/dev/null 2>&1 || true; fi",
    "fi",
    'if [ -z "$used" ]; then',
    "rm -f /etc/samba/meepearl.conf",
    "limited=",
    "if [ -e /etc/systemd/system/smbd.service.d/meepearl.conf ]; then limited=yes; fi",
    "rm -f /etc/systemd/system/smbd.service.d/meepearl.conf",
    "rmdir /etc/systemd/system/smbd.service.d 2>/dev/null || true",
    "if [ -d /run/systemd/system ]; then",
    "systemctl daemon-reload >/dev/null 2>&1 || true",
    'if [ -n "$limited" ]; then systemctl try-restart smbd.service'
    " >/dev/null 2>&1 || true; fi",
    "fi",
    "fi",
]
# Every line of the postrm that is not a comment or blank, as it must be:
# the purge branch as above, the other branches, and nothing else anywhere.
POSTRM_CODE: List[str] = [
    "#!/bin/sh",
    "set -e",
    'case "$1" in',
    "purge)",
    *POSTRM_PURGE,
    ";;",
    "remove)",
    NFT_LINE,
    ";;",
    "upgrade|failed-upgrade|abort-install|abort-upgrade|disappear)",
    ";;",
    "*)",
    'echo "postrm called with unknown argument \\`$1\'" >&2',
    "exit 1",
    ";;",
    "esac",
    "#DEBHELPER#",
    "exit 0",
]


def postrm_code(text: str) -> list[str]:
    """The lines of a postrm that are not blank nor comments (the shebang and
    the token of debhelper are kept: they are not comments to it)."""
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip()
        and (
            not line.strip().startswith("#")
            or line.strip() in ("#!/bin/sh", "#DEBHELPER#")
        )
    ]


def postrm_problems(text: str) -> list[str]:
    """What is wrong with the text of a postrm: every line of code must be
    one of POSTRM_CODE, in that order, so that nothing can be added anywhere
    (a removal, a move, a write, a shell started). Empty when all is as
    expected."""
    code = postrm_code(text)
    if code == POSTRM_CODE:
        return []
    return [
        f"not the expected line {number}: {line!r}"
        for number, (line, expected) in enumerate(
            zip(code + [None] * len(POSTRM_CODE), POSTRM_CODE + [None] * len(code)),
            start=1,
        )
        if line != expected
    ]


class PostrmTextTest(TestCase):
    """The postrm is read, never run: it removes files of the real system."""

    ALLOWED = {
        "/etc/meepearl-acme",
        "/var/lib/meepearl-acme",
        "/etc/meepearl/tls",
        "/etc/meepearl/config.d/50-certificate.toml",
        "/etc/apt/sources.list.d/meepearl-backports.sources",
        "/etc/samba/meepearl.conf",
        "/etc/systemd/system/smbd.service.d/meepearl.conf",
    }

    def text(self) -> str:
        return (DEBIAN / "meepearl.postrm").read_text()

    def code(self) -> list[str]:
        return [
            line.strip()
            for line in self.text().splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

    def purge_branch(self) -> list[str]:
        lines = self.code()
        start = lines.index("purge)")
        end = next(i for i in range(start, len(lines)) if lines[i] == ";;")
        return lines[start:end]

    def test_the_file_is_there_with_a_shebang_the_debhelper_token_and_good_syntax(
        self,
    ) -> None:
        path = DEBIAN / "meepearl.postrm"
        expect(path.exists()).to_equal(True)
        text = self.text()
        expect(text.startswith("#!/bin/sh\n")).to_equal(True)
        expect("\nset -e\n" in text).to_equal(True)
        expect(text.count("#DEBHELPER#")).to_equal(1)
        for shell in ("sh", "dash"):
            done = subprocess.run(
                [shell, "-n", str(path)], capture_output=True, text=True
            )
            expect((shell, done.stderr, done.returncode)).to_equal((shell, "", 0))

    def test_the_real_postrm_is_exactly_what_is_expected(self) -> None:
        expect(postrm_problems(self.text())).to_equal([])

    def test_a_rewritten_purge_branch_or_a_removal_elsewhere_is_reported(self) -> None:
        real = self.text()
        mutations = {
            "find in purge": real.replace(
                "    rm -f /etc/meepearl/config.d/50-certificate.toml\n",
                "    rm -f /etc/meepearl/config.d/50-certificate.toml\n"
                "    find /etc -delete\n",
            ),
            "variable": real.replace(
                "    rm -f /etc/meepearl/config.d/50-certificate.toml\n",
                "    rm -f /etc/meepearl/config.d/50-certificate.toml\n"
                '    d=/var/lib/meepearl; rm -r "$d"\n',
            ),
            "nested case": real.replace(
                "    rm -f /etc/meepearl/config.d/50-certificate.toml\n",
                "    rm -f /etc/meepearl/config.d/50-certificate.toml\n"
                '    case "$2" in x) rm -rf /etc/meepearl;;\n    esac\n',
            ),
            "rm outside": real.replace(
                "  *)\n",
                "  *)\n    rm -rf /var/lib/meepearl\n",
            ),
            "redirection outside": real.replace("exit 0\n", "exit 0\n: > /etc/fstab\n"),
            "eval outside": real.replace("exit 0\n", 'eval "$1"\nexit 0\n'),
            "shred outside": real.replace("exit 0\n", "shred -u /etc/fstab\nexit 0\n"),
            "truncate outside": real.replace(
                "exit 0\n", "truncate -s 0 /etc/fstab\nexit 0\n"
            ),
            "chmod outside": real.replace("exit 0\n", "chmod 777 /etc\nexit 0\n"),
            "sh -c outside": real.replace("exit 0\n", "sh -c 'rm -rf /etc'\nexit 0\n"),
            "no table taken away": real.replace(NFT_LINE, ":"),
            "another table": real.replace("inet meepearl", "inet filter"),
            "flush outside": real.replace("exit 0\n", "nft flush ruleset\nexit 0\n"),
        }
        for name, text in mutations.items():
            expect((name, text != real)).to_equal((name, True))
            expect((name, postrm_problems(text) != [])).to_equal((name, True))

    def test_every_rm_is_inside_the_purge_branch(self) -> None:
        in_rm = [line for line in self.code() if re.search(r"\brm\b", line)]
        in_branch = [line for line in self.purge_branch() if re.search(r"\brm\b", line)]
        expect(len(in_rm) > 0).to_equal(True)
        expect(in_rm).to_equal(in_branch)

    def test_the_paths_removed_are_exactly_those_written_out(self) -> None:
        removed = []
        for line in self.code():
            match = re.match(r"(?:then\s+)?rm\s+((?:-\w+\s+)*)(.*)$", line)
            if not match:
                continue
            for path in shlex.split(match.group(2)):
                expect((line, any(c in path for c in "$*?[`~"))).to_equal((line, False))
                expect((line, ".." in path)).to_equal((line, False))
                expect((line, path.startswith("/"))).to_equal((line, True))
                removed.append(path)
        expect(sorted(removed)).to_equal(sorted(self.ALLOWED))
        expect("/var/lib/meepearl" in removed).to_equal(False)
        expect("/etc/meepearl" in removed).to_equal(False)
        expect(
            [line for line in self.code() if re.search(r"\brm\b.*\*", line)]
        ).to_equal([])

    def test_the_apt_source_is_taken_away_only_when_it_is_the_one_written(self) -> None:
        text = self.text()
        expect("grep -qx 'Suites: trixie-backports'" in text).to_equal(True)
        expect('= "Types: deb"' in text).to_equal(True)
        expect(text.index("grep -qx") < text.index("rm -f /etc/apt")).to_equal(True)

    def test_the_line_in_the_settings_of_samba_goes_before_the_file_it_names(
        self,
    ) -> None:
        lines = self.purge_branch()
        (found,) = [one for one in lines if "sed -i --follow" in one]
        expect(
            lines.index(found) < lines.index("rm -f /etc/samba/meepearl.conf")
        ).to_equal(True)
        line = found.removesuffix(" || used=yes")
        with tempfile.TemporaryDirectory() as folder:
            settings = pathlib.Path(folder) / "smb.conf"
            settings.write_text(
                "[global]\ninclude = /etc/samba/other.conf\n"
                "include = /etc/samba/meepearl.conf\n"
            )
            *command, target = shlex.split(line)
            expect(target).to_equal("/etc/samba/smb.conf")
            subprocess.run([*command, str(settings)], check=True, timeout=20)
            expect(settings.read_text()).to_equal(
                "[global]\ninclude = /etc/samba/other.conf\n"
            )

    def _purged(
        self,
        ours: bool,
        settings: str = "",
        accounts: str = "",
        wrong: bool = False,
        shared_too: bool = True,
        before: bool = False,
        sed: str = "",
    ) -> tuple[str, str, Optional[str], str]:
        """The part of the purge that is for Samba, in a folder of its own with
        stand-ins: what was called, then what is left of the settings of Samba,
        of the file of the share, and what was said."""
        text = self.text()
        start = text.index("    used=\n")
        part = text[start:].partition("  ;;")[0]
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            for name in ("samba", "system", "bin"):
                (root / name).mkdir()
            part = part.replace("/etc/samba", str(root / "samba"))
            part = part.replace("/run/systemd/system", str(root / "system"))
            part = part.replace("/etc/systemd/system", str(root / "units"))
            limits = root / "units/smbd.service.d/meepearl.conf"
            limits.parent.mkdir(parents=True)
            limits.write_text("[Service]\n")
            expect(re.findall(r"(?<![\w/.-])/(?:etc|run|var|usr)/", part)).to_equal([])
            other = f"[homes]\n{settings}"
            line = f"include = {root}/samba/meepearl.conf\n"
            (root / "samba/smb.conf").write_text(other + line)
            shared = root / "samba/meepearl.conf"
            closed = "[global]\n   hosts deny = ALL\n" if ours else ""
            mark = (
                "# The account meepearl of Samba was there before.\n" if before else ""
            )
            section = "[meepearl]\n   path = /srv/x\n" if shared_too else ""
            shared.write_text(mark + closed + section)
            answers = {
                "testparm": "exit 1" if wrong else f"cat {root}/samba/*.conf",
                "pdbedit": f"printf '%s' '{accounts}'",
                "smbd": "exit 98",
                **({"sed": sed} if sed else {}),
            }
            for name in (*answers, "smbpasswd", "smbcontrol", "systemctl"):
                stub = root / "bin" / name
                stub.write_text(
                    f'#!/bin/sh\necho "{name} $1 $2 $3" >> {root}/calls\n'
                    + answers.get(name, "")
                )
                stub.chmod(0o755)
            done = subprocess.run(
                ["sh", "-c", "set -e\n" + part],
                env={"PATH": f"{root}/bin:/usr/bin:/bin"},
                capture_output=True,
                text=True,
                timeout=20,
            )
            expect((done.stderr, done.returncode)).to_equal(("", 0))
            calls = (root / "calls").read_text()
            kept = (root / "samba/smb.conf").read_text().replace(line, "<line>")
            # The limits of the service go, or stay, with the file; the folder
            # that held them goes with them.
            expect(limits.exists()).to_equal(shared.exists())
            expect(limits.parent.exists()).to_equal(shared.exists())
            told = "systemctl daemon-reload  \nsystemctl try-restart smbd.service "
            expect(told in calls).to_equal(not shared.exists())
            return (
                calls,
                kept,
                shared.read_text() if shared.exists() else None,
                (done.stdout),
            )

    def test_the_purge_stops_the_samba_that_the_script_installed(self) -> None:
        calls, settings, shared, said = self._purged(ours=True)
        expect("systemctl disable --now smbd.service" in calls).to_equal(True)
        expect((settings, shared, said)).to_equal(("[homes]\n", None, ""))
        # Another one goes on.
        calls, settings, shared, said = self._purged(ours=False)
        expect("disable" in calls).to_equal(False)
        expect((settings, shared, said)).to_equal(("[homes]\n", None, ""))

    def test_the_purge_removes_the_account_of_its_share_alone(self) -> None:
        for shared_too, before, removed in (
            (True, False, True),
            # Undone, then an account made by hand; or one that was there.
            (False, False, False),
            (True, True, False),
        ):
            for ours in (True, False):
                calls = self._purged(ours, shared_too=shared_too, before=before)[0]
                expect("smbpasswd -x meepearl" in calls).to_equal(removed)

    def test_the_purge_goes_on_and_keeps_the_file_that_is_still_named(self) -> None:
        for ours, settings in (
            (True, ""),
            (False, ""),
            (True, "[family]\n   path = /srv/family\n"),
        ):
            _, kept, shared, _ = self._purged(ours, settings, sed="exit 4")
            expect(kept).to_equal(f"[homes]\n{settings}<line>")
            expect(shared is None).to_equal(False)

    def test_the_purge_keeps_a_samba_with_another_use_closed(self) -> None:
        family = "[family]\n   path = /srv/family\n"
        for settings, accounts, wrong in (
            (family, "", False),
            ("", "someone:1000:", False),
            ("", "", True),
        ):
            calls, kept, shared, said = self._purged(True, settings, accounts, wrong)
            expect("disable" in calls).to_equal(False)
            expect("smbpasswd -x meepearl" in calls).to_equal(True)
            expect(kept).to_equal(f"[homes]\n{settings}<line>")
            expect(shared).to_equal("[global]\n   hosts deny = ALL\n")
            expect("Samba goes on" in said).to_equal(True)

    def test_a_removal_takes_the_table_of_the_firewall_away_and_does_no_more(
        self,
    ) -> None:
        lines = self.code()
        start = lines.index("remove)")
        end = next(i for i in range(start, len(lines)) if lines[i] == ";;")
        first = start + 1
        expect(lines[first:end]).to_equal([NFT_LINE])
        # The one place nft is named, and only the table of Meepearl.
        named = [line for line in lines if re.search(r"\bnft\b", line)]
        expect(named).to_equal([NFT_LINE])
        expect(NFT_LINE).to_equal(
            "if command -v nft >/dev/null 2>&1; then "
            "nft delete table inet meepearl 2>/dev/null || true; fi"
        )

    def test_the_postrm_is_clean_for_shellcheck_where_that_is_installed(self) -> None:
        if shutil.which("shellcheck") is None:
            self.skipTest("shellcheck is not installed")
        done = subprocess.run(
            ["shellcheck", "-s", "sh", str(DEBIAN / "meepearl.postrm")],
            capture_output=True,
            text=True,
        )
        expect((done.stdout, done.returncode)).to_equal(("", 0))

    def test_the_other_arguments_do_nothing_of_ours(self) -> None:
        lines = self.code()
        start = lines.index(
            "upgrade|failed-upgrade|abort-install|abort-upgrade|disappear)"
        )
        expect(lines[start + 1]).to_equal(";;")


class PolkitRuleShippedTest(TestCase):
    """The right to stop and restart the computer, which the buttons of
    the page need, reaches the installation by both packages."""

    def test_the_debian_package_installs_the_rule_where_polkit_reads_it(self) -> None:
        installed = (DEBIAN / "meepearl.install").read_text().splitlines()
        expect(
            "polkit/50-meepearl.rules usr/share/polkit-1/rules.d/" in installed
        ).to_equal(True)
        expect(
            "polkit/50-meepearl-update.rules usr/share/polkit-1/rules.d/" in installed
        ).to_equal(True)
        expect((DEBIAN.parent / "polkit" / "50-meepearl.rules").is_file()).to_equal(
            True
        )

    def test_the_rpm_package_installs_the_same_rule_there(self) -> None:
        spec = (ROOT / "dist" / "rpm" / "meepearl.spec").read_text()
        expect("/build/dist/polkit/50-meepearl.rules" in spec).to_equal(True)
        expect("%{_datadir}/polkit-1/rules.d/50-meepearl.rules" in spec).to_equal(True)
        files = spec.split("%files", 1)[1].split("%changelog", 1)[0]
        expect(
            "%{_datadir}/polkit-1/rules.d/50-meepearl.rules" in files.splitlines()
        ).to_equal(True)
        # Not the one of the update: this package has no such service.
        expect("50-meepearl-update" in spec).to_equal(False)
        expect("meepearl-update.service" in spec).to_equal(False)

    def test_the_package_recommends_what_answers_for_the_rule(self) -> None:
        # Recommended, not required: without it the buttons are refused,
        # as the page says, and the rest works.
        expect("polkitd" in _control_field("Recommends").split(", ")).to_equal(True)
        expect("polkitd" in _control_field("Depends")).to_equal(False)
        spec = (ROOT / "dist" / "rpm" / "meepearl.spec").read_text()
        expect("Requires:       polkit\n" in spec).to_equal(True)

    def test_the_build_looks_for_the_rule_in_the_package(self) -> None:
        expect(
            "usr/share/polkit-1/rules\\.d/50-meepearl\\.rules" in _script()
        ).to_equal(True)

    def test_the_check_of_the_contents_fails_without_the_rule(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            wanted: Dict[str, Optional[str]] = {
                "etc/meepearl/config.toml": "",
                "etc/meepearl/config.d": None,
                "opt/venvs/meepearl/dist/index.html": "",
                "opt/venvs/meepearl/dist/assets/index-Q-zpu2Rs.js.gz": "",
                PROFILE: "",
                "usr/lib/meepearl/take-over": "",
                "opt/venvs/meepearl/dist/guide/en/contents.json": "",
                "opt/venvs/meepearl/dist/guide/en/contents.json.gz": "",
                "opt/venvs/meepearl/dist/guide/fr/contents.json": "",
                "lib/systemd/system/meepearl.service": "",
                "usr/sbin/meepearl-setup-pi": "",
                **ACME_PLACES,
                **FIREWALL_PLACES,
            }
            without = _make_deb(pathlib.Path(folder) / "without", wanted, {})
            done = _check("check_contents", without)
            expect(done.returncode).to_equal(1)
            expect("50-meepearl" in done.stderr).to_equal(True)
            wanted[RULE_PLACE] = ""
            wanted[UPDATE_RULE_PLACE] = ""
            with_rule = _make_deb(pathlib.Path(folder) / "with", wanted, {})
            expect(_check("check_contents", with_rule).returncode).to_equal(0)

    def test_a_version_is_not_made_without_a_key_to_check_updates_with(self) -> None:
        # It could not be updated from its page, ever.
        wanted: Dict[str, Optional[str]] = {
            "etc/meepearl/config.toml": "",
            "etc/meepearl/config.d": None,
            "opt/venvs/meepearl/dist/index.html": "",
            "opt/venvs/meepearl/dist/assets/index-Q-zpu2Rs.js.gz": "",
            PROFILE: "",
            "usr/lib/meepearl/take-over": "",
            "opt/venvs/meepearl/dist/guide/en/contents.json": "",
            "opt/venvs/meepearl/dist/guide/en/contents.json.gz": "",
            "opt/venvs/meepearl/dist/guide/fr/contents.json": "",
            "lib/systemd/system/meepearl.service": "",
            "usr/sbin/meepearl-setup-pi": "",
            "usr/lib/meepearl/update-keys/README": "",
            RULE_PLACE: "",
            UPDATE_RULE_PLACE: "",
            **ACME_PLACES,
            **FIREWALL_PLACES,
        }
        version = {"Version": "2.0.0-1+trixie"}
        with tempfile.TemporaryDirectory() as folder:
            top = pathlib.Path(folder)
            done = _check("check_contents", _make_deb(top / "none", wanted, version))
            expect(done.returncode).to_equal(1)
            expect("dist/update-keys" in done.stderr).to_equal(True)
            # A build to try may do without.
            trial = {"Version": "2.0.0~dev7-1+trixie"}
            done = _check("check_contents", _make_deb(top / "trial", wanted, trial))
            expect((done.stderr, done.returncode)).to_equal(("", 0))
            wanted["usr/lib/meepearl/update-keys/meepearl-1.pem"] = ""
            done = _check("check_contents", _make_deb(top / "one", wanted, version))
            expect((done.stderr, done.returncode)).to_equal(("", 0))

    def test_the_check_of_the_contents_fails_without_the_folder_of_drop_ins(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as folder:
            wanted: Dict[str, Optional[str]] = {
                "etc/meepearl/config.toml": "",
                "opt/venvs/meepearl/dist/index.html": "",
                "opt/venvs/meepearl/dist/assets/index-Q-zpu2Rs.js.gz": "",
                PROFILE: "",
                "usr/lib/meepearl/take-over": "",
                "opt/venvs/meepearl/dist/guide/en/contents.json": "",
                "opt/venvs/meepearl/dist/guide/en/contents.json.gz": "",
                "opt/venvs/meepearl/dist/guide/fr/contents.json": "",
                "lib/systemd/system/meepearl.service": "",
                "usr/sbin/meepearl-setup-pi": "",
                RULE_PLACE: "",
                UPDATE_RULE_PLACE: "",
                **ACME_PLACES,
                **FIREWALL_PLACES,
            }
            without = _make_deb(pathlib.Path(folder) / "without", wanted, {})
            done = _check("check_contents", without)
            expect(done.returncode).to_equal(1)
            # The pattern is written as a regular expression.
            expect("config\\.d/" in done.stderr).to_equal(True)
            # A file of that name is not the folder.
            wanted["etc/meepearl/config.d"] = ""
            as_a_file = _make_deb(pathlib.Path(folder) / "file", wanted, {})
            expect(_check("check_contents", as_a_file).returncode).to_equal(1)
            wanted["etc/meepearl/config.d"] = None
            with_it = _make_deb(pathlib.Path(folder) / "with", wanted, {})
            expect(_check("check_contents", with_it).returncode).to_equal(0)

    def test_the_debian_package_makes_the_folder_of_drop_ins(self) -> None:
        dirs = (DEBIAN / "meepearl.dirs").read_text().splitlines()
        expect("etc/meepearl/config.d" in dirs).to_equal(True)

    def test_the_rpm_package_makes_the_folder_of_drop_ins(self) -> None:
        spec = (ROOT / "dist" / "rpm" / "meepearl.spec").read_text()
        expect(
            "install -d -m 0755 %{buildroot}%{_sysconfdir}/meepearl/config.d" in spec
        ).to_equal(True)
        files = spec.split("%files", 1)[1].split("%changelog", 1)[0]
        expect("%dir %{_sysconfdir}/meepearl/config.d" in files.splitlines()).to_equal(
            True
        )


def _script() -> str:
    return SCRIPT.read_text()


def _make_deb(
    top: pathlib.Path, files: Mapping[str, Optional[str]], fields: Mapping[str, str]
) -> pathlib.Path:
    # A package with only what a check looks at, made by dpkg itself.
    (top / "DEBIAN").mkdir(parents=True)
    for name, text in files.items():
        place = top / name
        place.parent.mkdir(parents=True, exist_ok=True)
        if text is None:
            # A folder.
            place.mkdir(exist_ok=True)
        else:
            place.write_text(text)
    control = {
        "Package": "meepearl",
        "Version": "1.0~dev1",
        "Architecture": "all",
        "Maintainer": "x <x@example.org>",
        "Description": "test",
        **fields,
    }
    (top / "DEBIAN" / "control").write_text(
        "".join(f"{key}: {value}\n" for key, value in control.items())
    )
    deb = top.parent / (top.name + ".deb")
    done = subprocess.run(
        ["dpkg-deb", "--root-owner-group", "-b", str(top), str(deb)],
        capture_output=True,
        text=True,
    )
    expect((done.stderr, done.returncode)).to_equal(("", 0))
    return deb


def _check(function: str, deb: pathlib.Path) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(
        ["bash", "-c", f'source "{SCRIPT}" --lib; {function} "$1"', "bash", str(deb)],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )


HELPER: pathlib.Path = DEBIAN / "python-depends"


class PythonDependsTest(TestCase):
    """The package asks for the Python it was built with: its virtualenv
    links to the system's python3 and keeps its modules under lib/python3.X."""

    def _run(self, *arguments: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([str(HELPER), *arguments], capture_output=True, text=True)

    def test_it_asks_for_that_minor_version_and_no_other(self) -> None:
        for minor, asked in (
            ("3.13", "python3 (>= 3.13~), python3 (<< 3.14)"),
            ("3.11", "python3 (>= 3.11~), python3 (<< 3.12)"),
            ("3.9", "python3 (>= 3.9~), python3 (<< 3.10)"),
        ):
            done = self._run(minor)
            expect((minor, done.stdout, done.returncode)).to_equal(
                (minor, asked + "\n", 0)
            )

    def test_it_refuses_what_is_not_a_python_3_version(self) -> None:
        # What it prints ends in the control file of the package.
        bad_ones = ("3", "3.x", "2.7", "3.13; rm", "3.13\n3.14", "")
        # Nor one the shell would count in another way, or with more in it.
        for bad in bad_ones + ("3.08", "3.010", "3.1 ", "3.PPID", "3.1x"):
            done = self._run(bad)
            expect((bad, done.stdout, done.returncode)).to_equal((bad, "", 2))

    def test_without_an_argument_it_asks_the_system_for_its_python(self) -> None:
        # With a py3versions of its own on the path, so that nothing
        # depends on the machine the test runs on.
        with tempfile.TemporaryDirectory() as folder:
            stub = pathlib.Path(folder) / "py3versions"
            stub.write_text("#!/bin/sh\necho 3.12\n")
            stub.chmod(0o755)
            done = subprocess.run(
                [str(HELPER)],
                capture_output=True,
                text=True,
                env={"PATH": f"{folder}:/usr/bin:/bin"},
            )
        expect((done.stdout, done.returncode)).to_equal(
            ("python3 (>= 3.12~), python3 (<< 3.13)\n", 0)
        )

    def test_it_is_a_script_that_can_be_run_and_is_clean(self) -> None:
        expect(os.access(HELPER, os.X_OK)).to_equal(True)
        expect(HELPER.read_text().startswith("#!/bin/sh\n")).to_equal(True)
        for command in (["sh", "-n"], ["shellcheck", "-s", "sh"]):
            done = subprocess.run(
                [*command, str(HELPER)], capture_output=True, text=True
            )
            expect((command, done.stdout, done.returncode)).to_equal((command, "", 0))

    def test_the_rules_hand_its_answer_to_the_package(self) -> None:
        rules = (DEBIAN / "rules").read_text()
        # A helper that refuses must stop the build, not give a package
        # that asks for no Python at all.
        expect(
            "python_depends=$$(sh $(DEB_DEBIAN_DIR)python-depends) || exit 1;" in rules
        ).to_equal(True)
        expect('-Vpython:Depends="$$python_depends"' in rules).to_equal(True)
        # Still no dependency on the Python modules themselves: the
        # virtualenv has its own (commit 6f5cf56).
        expect("-Vpython:Depends=\n" in rules).to_equal(False)

    def test_the_build_fails_when_the_package_names_no_python(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            top = pathlib.Path(folder)
            bare = _make_deb(top / "bare", {}, {"Depends": "adduser, python3"})
            done = _check("check_dependencies", bare)
            expect(done.returncode).to_equal(1)
            expect("python3 (>=" in done.stderr).to_equal(True)
            asked = _make_deb(
                top / "asked",
                {},
                {"Depends": "adduser, python3 (>= 3.13~), python3 (<< 3.14)"},
            )
            expect(_check("check_dependencies", asked).returncode).to_equal(0)


def _debhelper_block(body: str, unit: "str | tuple[str, ...]", quoted: bool) -> str:
    # One unit, or several that one call of debhelper handles together.
    units = (unit,) if isinstance(unit, str) else unit
    name = " ".join(f"'{one}'" if quoted else one for one in units)
    return (
        "# Automatically added by dh_installsystemd/13.24.2\n"
        + body.replace("UNIT", name)
        + "# End automatically added section\n"
    )


_DONT_ENABLE = """\
if [ "$1" = "configure" ] || [ "$1" = "abort-upgrade" ] \\
|| [ "$1" = "abort-deconfigure" ] || [ "$1" = "abort-remove" ] ; then
\tif deb-systemd-helper debian-installed UNIT; then
\t\t# This will only remove masks created by d-s-h on package removal.
\t\tdeb-systemd-helper unmask UNIT >/dev/null || true

\t\tif deb-systemd-helper --quiet was-enabled UNIT; then
\t\t\t# Create new symlinks, if any.
\t\t\tdeb-systemd-helper enable UNIT >/dev/null || true
\t\tfi
\tfi

\t# Update the statefile to add new symlinks (if any), which need to be cleaned
\t# up on purge. Also remove old symlinks.
\tdeb-systemd-helper update-state UNIT >/dev/null || true
fi
"""
_ENABLE = """\
if [ "$1" = "configure" ] || [ "$1" = "abort-upgrade" ] \\
|| [ "$1" = "abort-deconfigure" ] || [ "$1" = "abort-remove" ] ; then
\t# was-enabled defaults to true, so new installations run enable.
\tif deb-systemd-helper --quiet was-enabled UNIT; then
\t\tdeb-systemd-helper enable UNIT >/dev/null || true
\telse
\t\tdeb-systemd-helper update-state UNIT >/dev/null || true
\tfi
fi
"""
_STOP = """\
if [ -d /run/systemd/system ] && [ "$1" = remove ]; then
\tdeb-systemd-invoke stop UNIT >/dev/null || true
fi
"""
_PURGE = """\
if [ "$1" = "remove" ]; then
\tif [ -x "/usr/bin/deb-systemd-helper" ]; then
\t\tdeb-systemd-helper mask UNIT >/dev/null || true
\tfi
fi

if [ "$1" = "purge" ]; then
\tif [ -x "/usr/bin/deb-systemd-helper" ]; then
\t\tdeb-systemd-helper purge UNIT >/dev/null || true
\t\tdeb-systemd-helper unmask UNIT >/dev/null || true
\tfi
fi
"""
_OUR_RESTART = """\
if [ "$1" = configure ] && [ -n "${2:-}" ] && [ -d /run/systemd/system ]; then
  systemctl --system daemon-reload >/dev/null || true
  deb-systemd-invoke try-restart meepearl.service || \\
    echo "meepearl: Meepearl did not start again" >&2
fi
"""
_OUR_POSTRM: str = (
    (DEBIAN / "meepearl.postrm")
    .read_text()
    .split("\nset -e\n", 1)[1]
    .split("#DEBHELPER#", 1)[0]
)
_OUR_STOP: str = (
    (DEBIAN / "meepearl.prerm")
    .read_text()
    .split("\nset -e\n", 1)[1]
    .split("#DEBHELPER#", 1)[0]
)
_MAIN = "meepearl.service"
_GADGET = "meepearl-usb-gadget.service"
_ACME_TIMER = "meepearl-acme-renew.timer"
_ACME_SERVICE = "meepearl-acme-renew.service"
_FIREWALL = "meepearl-firewall.service"
_FIREWALL_UNDO = "meepearl-firewall-undo.service"


def _scripts(
    quoted: bool = True, together: bool = False, undo: bool = False
) -> "dict[str, str]":
    """What debhelper is believed to make of the rules (the first real build
    is the judge). The two units of the renewal have a block each, or,
    `together`, one block that names both, as one call of debhelper for
    several units would. The firewall has a block; the static undo unit has
    none, or, `undo`, one in each script as for the others."""
    block = lambda body, unit: _debhelper_block(body, unit, quoted)  # noqa: E731
    acme = [(_ACME_TIMER, _ACME_SERVICE)] if together else [_ACME_TIMER, _ACME_SERVICE]
    units = [_FIREWALL, *([_FIREWALL_UNDO] if undo else [])]
    return {
        "postinst": (
            "#!/bin/sh\nset -e\n"
            + block(_DONT_ENABLE, _MAIN)
            + block(_ENABLE, _GADGET)
            + "".join(block(_DONT_ENABLE, unit) for unit in acme)
            + "".join(block(_DONT_ENABLE, unit) for unit in units)
            + _OUR_RESTART
            + "exit 0\n"
        ),
        "prerm": (
            "#!/bin/sh\nset -e\n"
            + _OUR_STOP
            + block(_STOP, _MAIN)
            + block(_STOP, _GADGET)
            + "".join(block(_STOP, unit) for unit in acme)
            + "".join(block(_STOP, unit) for unit in units)
        ),
        "postrm": (
            "#!/bin/sh\nset -e\n"
            + _OUR_POSTRM
            + block(_PURGE, _MAIN)
            + block(_PURGE, _GADGET)
            + "".join(block(_PURGE, unit) for unit in acme)
            + "".join(block(_PURGE, unit) for unit in units)
        ),
    }


def _write_scripts(
    folder: pathlib.Path,
    quoted: bool = True,
    together: bool = False,
    undo: bool = False,
    **changes: str,
) -> None:
    """The scripts of `_scripts`; `changes` replaces a whole script or adds
    to it."""
    scripts = _scripts(quoted, together, undo)
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in {**scripts, **changes}.items():
        (folder / name).write_text(text)


def _check_scripts_in(folder: pathlib.Path) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(
        [
            "bash",
            "-c",
            f'source "{SCRIPT}" --lib; check_maintainer_scripts "$1"',
            "bash",
            str(folder),
        ],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )


class CheckMaintainerScriptsTest(TestCase):
    """The scripts debhelper makes from the rules are looked at, not only
    the rules: a build whose package would start Meepearl by itself fails."""

    def _fixture(self, **changes: str) -> "subprocess.CompletedProcess[str]":
        with tempfile.TemporaryDirectory() as folder:
            quoted = changes.pop("quoted", "yes") == "yes"
            together = changes.pop("together", "no") == "yes"
            undo = changes.pop("undo", "no") == "yes"
            _write_scripts(pathlib.Path(folder), quoted, together, undo, **changes)
            return _check_scripts_in(pathlib.Path(folder))

    def _fails_saying(self, mention: str, **changes: str) -> None:
        done = self._fixture(**changes)
        expect((mention, done.returncode, done.stdout)).to_equal((mention, 1, ""))
        expect((mention, mention in done.stderr, done.stderr)).to_equal(
            (mention, True, done.stderr)
        )

    def test_good_scripts_pass_with_quoted_unit_names(self) -> None:
        done = self._fixture()
        expect((done.stderr, done.returncode)).to_equal(("", 0))
        expect(done.stdout.strip()).to_equal("maintainer scripts OK")

    def test_good_scripts_pass_with_bare_unit_names(self) -> None:
        done = self._fixture(quoted="no")
        expect((done.stderr, done.returncode)).to_equal(("", 0))
        expect(done.stdout.strip()).to_equal("maintainer scripts OK")

    def test_good_scripts_pass_with_one_block_for_both_units_of_the_renewal(
        self,
    ) -> None:
        for quoted in ("yes", "no"):
            done = self._fixture(together="yes", quoted=quoted)
            expect((quoted, done.stderr, done.returncode)).to_equal((quoted, "", 0))
            expect(done.stdout.strip()).to_equal("maintainer scripts OK")

    def _postinst(self) -> str:
        return (
            "#!/bin/sh\nset -e\n"
            + _debhelper_block(_DONT_ENABLE, _MAIN, True)
            + _debhelper_block(_ENABLE, _GADGET, True)
            + _debhelper_block(_DONT_ENABLE, _ACME_TIMER, True)
            + _debhelper_block(_DONT_ENABLE, _ACME_SERVICE, True)
            + _debhelper_block(_DONT_ENABLE, _FIREWALL, True)
            + _OUR_RESTART
            + "exit 0\n"
        )

    def test_it_fails_on_a_block_for_the_renewal_without_debian_installed(
        self,
    ) -> None:
        for unit in (_ACME_TIMER, _ACME_SERVICE):
            block = _debhelper_block(_DONT_ENABLE, unit, True)
            text = self._postinst().replace(
                block, block.replace("debian-installed", "installed")
            )
            self._fails_saying("renewal lacks debian-installed", postinst=text)

    def test_it_fails_on_a_block_for_the_renewal_that_enables_a_new_installation(
        self,
    ) -> None:
        for unit in (_ACME_TIMER, _ACME_SERVICE):
            block = _debhelper_block(_DONT_ENABLE, unit, True)
            text = self._postinst().replace(
                block,
                block.replace(
                    f"if deb-systemd-helper debian-installed '{unit}'; then",
                    "# was-enabled defaults to true, so new installations run enable.\n"
                    f"\tif deb-systemd-helper debian-installed '{unit}'; then",
                ),
            )
            self._fails_saying(
                "renewal says new installations run enable", postinst=text
            )

    def test_it_fails_when_the_enabling_form_is_used_for_the_timer(self) -> None:
        text = self._postinst().replace(
            _debhelper_block(_DONT_ENABLE, _ACME_TIMER, True),
            _debhelper_block(_ENABLE, _ACME_TIMER, True),
        )
        self._fails_saying("renewal lacks debian-installed", postinst=text)

    def test_it_fails_without_a_block_for_the_timer_of_the_renewal(self) -> None:
        text = self._postinst().replace(
            _debhelper_block(_DONT_ENABLE, _ACME_TIMER, True), ""
        )
        self._fails_saying("no block for meepearl-acme-renew.timer", postinst=text)

    def test_it_fails_without_any_block_for_the_renewal(self) -> None:
        text = (
            "#!/bin/sh\nset -e\n"
            + _debhelper_block(_DONT_ENABLE, _MAIN, True)
            + _debhelper_block(_ENABLE, _GADGET, True)
            + _OUR_RESTART
            + "exit 0\n"
        )
        self._fails_saying("no block for meepearl-acme-renew.timer", postinst=text)

    def test_it_fails_on_a_prerm_that_stops_the_renewal_whatever_the_reason(
        self,
    ) -> None:
        for unit in (_ACME_TIMER, _ACME_SERVICE):
            stop = _debhelper_block(_STOP, unit, True)
            wrong = stop.replace(' && [ "$1" = remove ]', "")
            prerm = (
                "#!/bin/sh\n"
                + _debhelper_block(_STOP, _MAIN, True)
                + _debhelper_block(_STOP, _GADGET, True)
                + wrong
            )
            self._fails_saying("prerm: a block stops a unit", prerm=prerm)

    def test_it_fails_on_a_prerm_that_stops_the_timer_on_an_upgrade(self) -> None:
        stop = _debhelper_block(_STOP, _ACME_TIMER, True).replace(
            '"$1" = remove', '"$1" = remove ] || [ "$1" = upgrade'
        )
        prerm = (
            "#!/bin/sh\n"
            + _debhelper_block(_STOP, _MAIN, True)
            + _debhelper_block(_STOP, _GADGET, True)
            + stop
        )
        self._fails_saying(
            "prerm: a block for one of the units mentions upgrade", prerm=prerm
        )

    def test_it_fails_on_a_postrm_that_does_not_purge_the_timer_of_the_renewal(
        self,
    ) -> None:
        postrm = (
            "#!/bin/sh\n"
            + _debhelper_block(_PURGE, _MAIN, True)
            + _debhelper_block(_PURGE, _GADGET, True)
            + _debhelper_block(_PURGE, _ACME_SERVICE, True)
        )
        self._fails_saying("purge' for meepearl-acme-renew.timer", postrm=postrm)

    def test_it_fails_on_a_postrm_that_lost_our_purge_of_the_certificate_files(
        self,
    ) -> None:
        postrm = (
            "#!/bin/sh\n"
            + _debhelper_block(_PURGE, _MAIN, True)
            + _debhelper_block(_PURGE, _GADGET, True)
            + _debhelper_block(_PURGE, _ACME_TIMER, True)
            + _debhelper_block(_PURGE, _ACME_SERVICE, True)
        )
        self._fails_saying("postrm does not remove /etc/meepearl-acme", postrm=postrm)

    def test_good_scripts_pass_with_blocks_for_the_static_undo_unit_too(self) -> None:
        for quoted in ("yes", "no"):
            done = self._fixture(undo="yes", quoted=quoted)
            expect((quoted, done.stderr, done.returncode)).to_equal((quoted, "", 0))

    def test_it_fails_on_a_postinst_that_enables_the_firewall(self) -> None:
        for unit in (_FIREWALL, _FIREWALL_UNDO):
            # The enabling form: a new installation enables it.
            text = _scripts(undo=True)["postinst"]
            block = _debhelper_block(_DONT_ENABLE, unit, True)
            text = text.replace(block, _debhelper_block(_ENABLE, unit, True))
            self._fails_saying("firewall lacks debian-installed", postinst=text)
            # The words that tell a new installation runs enable.
            text = _scripts(undo=True)["postinst"].replace(
                f"if deb-systemd-helper debian-installed '{unit}'; then",
                "# was-enabled defaults to true, so new installations run enable.\n"
                f"\tif deb-systemd-helper debian-installed '{unit}'; then",
            )
            self._fails_saying(
                "firewall says new installations run enable", postinst=text
            )

    def test_it_fails_without_a_block_for_the_firewall(self) -> None:
        text = self._postinst().replace(
            _debhelper_block(_DONT_ENABLE, _FIREWALL, True), ""
        )
        self._fails_saying("no block for meepearl-firewall.service", postinst=text)

    def test_it_fails_on_a_postinst_that_starts_a_unit_of_the_firewall(self) -> None:
        for line in (
            "deb-systemd-invoke start 'meepearl-firewall.service'",
            "deb-systemd-invoke try-restart meepearl-firewall.service",
            "systemctl start meepearl-firewall.service",
            "service meepearl-firewall restart",
            "invoke-rc.d meepearl-firewall start",
            "systemctl enable --now meepearl-firewall-undo.service",
        ):
            text = self._postinst().replace("exit 0\n", f"{line}\nexit 0\n")
            self._fails_saying(
                "starts or enables a unit of the firewall", postinst=text
            )

    def test_it_fails_on_a_start_of_the_firewall_inside_a_debhelper_block(self) -> None:
        extra = _debhelper_block(
            "deb-systemd-invoke start 'meepearl-firewall.service' "
            ">/dev/null || true\n",
            _FIREWALL,
            True,
        )
        self._fails_saying(
            "starts or enables a unit of the firewall",
            postinst=self._postinst() + extra,
        )

    def test_it_fails_on_a_start_of_the_firewall_in_the_prerm_or_the_postrm(
        self,
    ) -> None:
        good = _scripts()
        for script in ("prerm", "postrm"):
            for line in (
                "deb-systemd-invoke start meepearl-firewall.service",
                "systemctl restart meepearl-firewall-undo.service",
            ):
                self._fails_saying(
                    f"{script} starts or enables a unit of the firewall",
                    **{script: good[script] + f"{line}\n"},
                )

    def test_it_passes_a_comment_that_names_the_firewall(self) -> None:
        # (A stop written by hand outside a block is refused: see below.)
        text = self._postinst().replace(
            "exit 0\n",
            "# systemctl start meepearl-firewall.service is for the owner\n" "exit 0\n",
        )
        done = self._fixture(postinst=text)
        expect((done.stderr, done.returncode)).to_equal(("", 0))

    # What is written by hand, outside the blocks debhelper added: the
    # installation or the upgrade never enables, starts or stops the firewall.

    def _by_hand(self, script: str, line: str, undo: bool = True) -> str:
        good = _scripts(undo=undo)[script]
        return (
            good.replace("exit 0\n", f"{line}\nexit 0\n")
            if ("exit 0\n" in good)
            else good + f"{line}\n"
        )

    def test_it_fails_on_a_postinst_that_enables_the_firewall_by_hand(self) -> None:
        for unit in (_FIREWALL, _FIREWALL_UNDO):
            for line in (
                f"deb-systemd-helper enable {unit}",
                f"deb-systemd-helper enable '{unit}' >/dev/null || true",
                "if deb-systemd-helper --quiet was-enabled "
                f"{unit}; then deb-systemd-helper enable {unit}; fi",
            ):
                self._fails_saying(
                    "enables a unit by deb-systemd-helper",
                    postinst=self._by_hand("postinst", line),
                    undo="yes",
                )

    def test_it_passes_the_enable_that_debhelper_writes_in_its_own_block(
        self,
    ) -> None:
        for quoted in ("yes", "no"):
            text = _scripts(quoted=quoted == "yes", undo=True)["postinst"]
            expect(
                "deb-systemd-helper enable" in text and "was-enabled" in text
            ).to_equal(True)
            done = self._fixture(undo="yes", quoted=quoted)
            expect((quoted, done.stderr, done.returncode)).to_equal((quoted, "", 0))

    def test_it_fails_on_a_link_under_a_wants_folder_for_the_firewall(self) -> None:
        for script in ("postinst", "prerm", "postrm"):
            for unit in (_FIREWALL, _FIREWALL_UNDO):
                for line in (
                    f"ln -sf /usr/lib/systemd/system/{unit} "
                    "/etc/systemd/system/multi-user.target.wants/",
                    f"ln -s ../{unit} "
                    f"/etc/systemd/system/multi-user.target.wants/{unit}",
                ):
                    self._fails_saying(
                        f"{script} makes a link under a .wants folder",
                        **{script: self._by_hand(script, line)},
                        undo="yes",
                    )

    def test_it_fails_on_a_stop_of_the_firewall_by_hand_in_any_script(self) -> None:
        for script in ("postinst", "prerm", "postrm"):
            for unit in (_FIREWALL, _FIREWALL_UNDO):
                for line in (
                    'case "$1" in upgrade) deb-systemd-invoke stop ' f"{unit} ;; esac",
                    f"systemctl stop {unit}",
                    f"service {unit.removesuffix('.service')} stop",
                    f"invoke-rc.d {unit.removesuffix('.service')} stop",
                ):
                    self._fails_saying(
                        f"{script} stops a unit outside a block",
                        **{script: self._by_hand(script, line)},
                        undo="yes",
                    )

    def test_it_passes_a_comment_that_has_one_of_the_three_shapes(self) -> None:
        for script in ("postinst", "prerm", "postrm"):
            lines = "".join(
                f"# {line}\n\t# {line}\n"
                for unit in (_FIREWALL, _FIREWALL_UNDO)
                for line in (
                    f"deb-systemd-helper enable {unit}",
                    f"ln -sf /usr/lib/systemd/system/{unit} "
                    "/etc/systemd/system/multi-user.target.wants/",
                    f"systemctl stop {unit}",
                    f"service {unit.removesuffix('.service')} stop",
                )
            )
            if script != "postinst":
                # (A comment with deb-systemd-invoke in it is one more line
                # for the check that postinst has only one of them.)
                lines += (
                    '# case "$1" in upgrade) deb-systemd-invoke stop '
                    f"{_FIREWALL} ;; esac\n"
                )
            done = self._fixture(
                **{script: self._by_hand(script, lines.rstrip("\n"))}, undo="yes"
            )
            expect((script, done.stderr, done.returncode)).to_equal((script, "", 0))

    def test_it_fails_on_a_prerm_that_stops_the_firewall_whatever_the_reason(
        self,
    ) -> None:
        for unit in (_FIREWALL, _FIREWALL_UNDO):
            good = _scripts(undo=True)["prerm"]
            stop = _debhelper_block(_STOP, unit, True)
            wrong = stop.replace(' && [ "$1" = remove ]', "")
            expect((unit, wrong != stop)).to_equal((unit, True))
            self._fails_saying(
                "prerm: a block stops a unit", prerm=good.replace(stop, wrong)
            )

    def test_it_fails_on_a_prerm_that_stops_the_firewall_on_an_upgrade(self) -> None:
        for unit in (_FIREWALL, _FIREWALL_UNDO):
            good = _scripts(undo=True)["prerm"]
            stop = _debhelper_block(_STOP, unit, True)
            wrong = stop.replace('"$1" = remove', '"$1" = remove ] || [ "$1" = upgrade')
            expect((unit, wrong != stop)).to_equal((unit, True))
            self._fails_saying(
                "prerm: a block for one of the units mentions upgrade",
                prerm=good.replace(stop, wrong),
            )

    def test_it_fails_on_a_postrm_that_does_not_purge_the_firewall(self) -> None:
        good = _scripts(undo=True)["postrm"]
        purge = _debhelper_block(_PURGE, _FIREWALL, True)
        expect(purge in good).to_equal(True)
        # Without it, and with only the undo unit's purge in its place.
        for postrm in (
            good.replace(purge, ""),
            good.replace(_FIREWALL, "other.service"),
        ):
            self._fails_saying("purge' for meepearl-firewall.service", postrm=postrm)

    def test_it_fails_on_a_postrm_without_the_line_that_takes_the_table_away(
        self,
    ) -> None:
        good = _scripts()["postrm"]
        expect(NFT_LINE in good).to_equal(True)
        for name, postrm in {
            "without": good.replace(NFT_LINE, ":"),
            "not an nft delete": good.replace("nft delete table", "nft list table"),
            "another table": good.replace("inet meepearl", "inet filter"),
        }.items():
            expect((name, postrm != good)).to_equal((name, True))
            self._fails_saying(
                "postrm does not take Meepearl's firewall table away", postrm=postrm
            )

    def test_it_fails_on_a_second_start_inside_a_debhelper_block(self) -> None:
        extra = _debhelper_block(
            "deb-systemd-invoke start 'meepearl.service' >/dev/null || true\n",
            _MAIN,
            True,
        )
        text = self._postinst() + extra
        self._fails_saying("deb-systemd-invoke", postinst=text)

    def test_it_fails_on_a_start_that_does_not_go_through_deb_systemd_invoke(
        self,
    ) -> None:
        for line in (
            "systemctl start meepearl.service",
            "service meepearl start",
            "invoke-rc.d meepearl restart",
            "systemctl enable --now meepearl.service",
        ):
            text = self._postinst().replace("exit 0\n", f"{line}\nexit 0\n")
            done = self._fixture(postinst=text)
            expect((line, done.returncode, done.stdout)).to_equal((line, 1, ""))
            expect(
                (line, f"{line}" in done.stderr, "ERROR: postinst" in done.stderr)
            ).to_equal((line, True, True))

    def test_it_fails_on_a_start_after_the_reload_on_the_same_line(self) -> None:
        line = (
            "systemctl --system daemon-reload >/dev/null || true; "
            "systemctl start meepearl.service"
        )
        text = self._postinst().replace("exit 0\n", f"{line}\nexit 0\n")
        done = self._fixture(postinst=text)
        expect((done.returncode, done.stdout)).to_equal((1, ""))
        expect(("systemctl start meepearl.service" in done.stderr)).to_equal(True)

    def test_it_passes_a_comment_and_debhelpers_own_reload(self) -> None:
        text = self._postinst().replace(
            "exit 0\n",
            "# the service will restart\n"
            "# systemctl start meepearl.service is for the owner\n"
            "\tsystemctl --system daemon-reload >/dev/null || true\n"
            "exit 0\n",
        )
        done = self._fixture(postinst=text)
        expect((done.stderr, done.returncode)).to_equal(("", 0))

    def test_it_fails_on_a_start_the_line_after_a_comment_with_a_backslash(
        self,
    ) -> None:
        # A comment does not go on over its backslash.
        text = self._postinst().replace(
            "exit 0\n",
            "# start it again: \\\nsystemctl start meepearl.service\nexit 0\n",
        )
        self._fails_saying("starts, restarts or enables something", postinst=text)

    def test_it_fails_on_a_start_cut_over_two_lines(self) -> None:
        for line in (
            "systemctl \\\n    start meepearl.service",
            "service meepearl \\\n    restart",
            "systemctl --system daemon-reload >/dev/null || true; \\\n"
            "  systemctl start meepearl.service",
        ):
            text = self._postinst().replace("exit 0\n", f"{line}\nexit 0\n")
            self._fails_saying("starts, restarts or enables something", postinst=text)

    def test_it_fails_without_our_stop_or_with_another(self) -> None:
        good = _scripts()["prerm"]
        for wrong in (
            good.replace(_OUR_STOP, ""),
            good.replace('[ -z "${2:-}" ] && ', "", 1),
            good.replace('"$1" = remove ]', '"$1" != purge ]', 1),
        ):
            expect(wrong == good).to_equal(False)
            self._fails_saying("prerm does not stop Meepearl on a removal", prerm=wrong)

    def test_only_samba_is_stopped_by_a_purge(self) -> None:
        good = _scripts()["postrm"]
        stop = "systemctl disable --now smbd.service"
        expect(good.count(stop)).to_equal(1)
        for other in (
            stop.replace("smbd", "meepearl"),
            stop.replace("smbd", "meepearl-usb-gadget"),
            stop.replace("smbd", "smbd nmbd"),
            f"systemctl stop meepearl.service; {stop}",
        ):
            self._fails_saying(
                "postrm stops a unit outside a block", postrm=good.replace(stop, other)
            )
        purge = good.split("  purge)\n", 1)[1].split("\n  ;;\n", 1)[0]
        for told in (
            "systemctl try-reload-or-restart smbd.service",
            "systemctl try-restart smbd.service",
        ):
            expect(good.count(told)).to_equal(1)
            self._fails_saying(
                "postrm starts a unit by hand",
                postrm=good.replace(told, told.replace("smbd", "meepearl")),
            )
            # At a purge, and at nothing else.
            expect(told in purge).to_equal(True)
        expect(stop in purge).to_equal(True)

    def test_it_fails_on_a_disable_or_a_mask_that_stops_it_now(self) -> None:
        for line in (
            "systemctl disable --now meepearl.service",
            "systemctl mask --now meepearl.service",
        ):
            for script in ("postinst", "prerm", "postrm"):
                self._fails_saying(
                    f"{script} stops a unit outside a block",
                    **{script: self._by_hand(script, line)},
                    undo="yes",
                )

    def test_it_fails_on_a_wants_link_or_an_enable_or_a_stop_named_by_a_variable(
        self,
    ) -> None:
        for script, mention, line in [
            (script, mention, line)
            for script in ("postinst", "prerm", "postrm")
            for mention, line in (
                (
                    "makes a link under a .wants folder",
                    'ln -s "../$unit" '
                    '"/etc/systemd/system/multi-user.target.wants/$unit"',
                ),
                (
                    "enables a unit by deb-systemd-helper",
                    'deb-systemd-helper enable "$unit"',
                ),
                ("stops a unit outside a block", 'systemctl stop "$unit"'),
            )
        ]:
            self._fails_saying(
                f"{script} {mention}",
                **{script: self._by_hand(script, line)},
                undo="yes",
            )

    def test_it_fails_on_a_second_start_after_ours_on_the_same_line(self) -> None:
        for more in (
            "|| deb-systemd-invoke start meepearl.service",
            "; deb-systemd-invoke restart meepearl-firewall.service",
            "&& deb-systemd-invoke try-restart meepearl.service",
        ):
            text = self._postinst().replace(
                "deb-systemd-invoke try-restart meepearl.service ||",
                f"deb-systemd-invoke try-restart meepearl.service {more}\n  true ||",
            )
            expect(text != self._postinst()).to_equal(True)
            self._fails_saying("exactly one", postinst=text)

    def test_it_fails_on_a_start_written_by_hand_in_prerm_or_postrm(self) -> None:
        for script in ("prerm", "postrm"):
            for line in (
                "systemctl restart meepearl.service",
                "systemctl start meepearl.service",
                "deb-systemd-invoke start meepearl.service",
                "service meepearl restart",
            ):
                self._fails_saying(
                    f"{script} starts a unit by hand",
                    **{script: self._by_hand(script, line)},
                    undo="yes",
                )

    def test_it_fails_when_our_line_that_starts_it_again_carries_more(self) -> None:
        for more in (
            "systemctl start meepearl.service",
            'echo "$(systemctl start meepearl.service)" >&2',
            'echo "`systemctl start meepearl.service`" >&2',
            'echo "did not start again" >&2; systemctl start meepearl.service',
        ):
            text = self._postinst().replace(
                'echo "meepearl: Meepearl did not start again" >&2', more
            )
            expect(text != self._postinst()).to_equal(True)
            self._fails_saying("starts, restarts or enables something", postinst=text)

    def test_it_passes_the_postinst_that_is_shipped(self) -> None:
        # The line that starts it again ends in a message that says "start".
        blocks = "".join(
            _debhelper_block(body, unit, True)
            for body, unit in (
                (_DONT_ENABLE, _MAIN),
                (_ENABLE, _GADGET),
                (_DONT_ENABLE, _ACME_TIMER),
                (_DONT_ENABLE, _ACME_SERVICE),
                (_DONT_ENABLE, _FIREWALL),
            )
        )
        shipped = (DEBIAN / "meepearl.postinst").read_text()
        text = shipped.replace("#DEBHELPER#", blocks)
        expect(text != shipped).to_equal(True)
        done = self._fixture(postinst=text)
        expect((done.stderr, done.returncode)).to_equal(("", 0))

    def test_it_fails_without_our_line_that_starts_it_again(self) -> None:
        text = self._postinst().replace(_OUR_RESTART, "")
        self._fails_saying("try-restart", postinst=text)

    def test_it_fails_on_two_deb_systemd_invoke_lines(self) -> None:
        text = self._postinst().replace(
            "exit 0\n", "deb-systemd-invoke try-restart meepearl.service\nexit 0\n"
        )
        self._fails_saying("exactly one", postinst=text)

    def test_it_fails_on_a_block_for_mariner_without_debian_installed(self) -> None:
        text = self._postinst().replace("debian-installed", "installed")
        self._fails_saying("debian-installed", postinst=text)

    def test_it_fails_on_a_block_for_mariner_that_enables_a_new_installation(
        self,
    ) -> None:
        text = self._postinst().replace(
            "if deb-systemd-helper debian-installed 'meepearl.service'; then",
            "# was-enabled defaults to true, so new installations run enable.\n"
            "\tif deb-systemd-helper debian-installed 'meepearl.service'; then",
        )
        self._fails_saying("new installations run enable", postinst=text)

    def test_it_fails_without_a_block_for_the_gadget_that_remembers(self) -> None:
        text = self._postinst().replace(
            _debhelper_block(_ENABLE, _GADGET, True),
            _debhelper_block(
                "deb-systemd-helper update-state UNIT >/dev/null || true\n",
                _GADGET,
                True,
            ),
        )
        self._fails_saying("was-enabled", postinst=text)

    def test_it_fails_on_a_prerm_that_stops_whatever_the_reason(self) -> None:
        stop = _debhelper_block(_STOP, _MAIN, True)
        wrong = stop.replace(' && [ "$1" = remove ]', "")
        self._fails_saying(
            "prerm",
            prerm="#!/bin/sh\n" + wrong + _debhelper_block(_STOP, _GADGET, True),
        )

    def test_it_fails_on_a_prerm_that_mentions_an_upgrade(self) -> None:
        stop = _debhelper_block(_STOP, _MAIN, True).replace(
            '"$1" = remove', '"$1" = remove ] || [ "$1" = upgrade'
        )
        self._fails_saying(
            "upgrade",
            prerm="#!/bin/sh\n" + stop + _debhelper_block(_STOP, _GADGET, True),
        )

    def test_it_fails_on_a_postrm_that_does_not_purge_the_unit(self) -> None:
        self._fails_saying(
            "purge",
            postrm="#!/bin/sh\n" + _debhelper_block(_PURGE, _GADGET, True),
        )

    def test_the_main_path_checks_the_scripts_where_it_checks_the_contents(
        self,
    ) -> None:
        text = SCRIPT.read_text()
        expect(
            '    check_contents "$deb"\n    check_scripts "$deb"\n'
            '    check_dependencies "$deb"\n' in text
        ).to_equal(True)

    def test_the_scripts_are_printed_before_the_verdict(self) -> None:
        body = SCRIPT.read_text().split("check_scripts() {", 1)[1].split("\n}\n", 1)[0]
        printed = body.index('cat "$')
        verdict = body.index("check_maintainer_scripts")
        expect(printed < verdict).to_equal(True)
        for name in ("postinst", "prerm", "postrm"):
            expect(name in body).to_equal(True)

    def test_check_scripts_reads_the_package_it_is_given(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            top = pathlib.Path(folder)
            _write_scripts(top / "pkg" / "DEBIAN")
            for name in ("postinst", "prerm", "postrm"):
                (top / "pkg" / "DEBIAN" / name).chmod(0o755)
            (top / "pkg" / "DEBIAN" / "control").write_text(
                "Package: meepearl\nVersion: 1.0\nArchitecture: all\n"
                "Maintainer: x <x@example.org>\nDescription: test\n"
            )
            deb = top / "pkg.deb"
            subprocess.run(
                ["dpkg-deb", "--root-owner-group", "-b", str(top / "pkg"), str(deb)],
                check=True,
                capture_output=True,
            )
            done = _check("check_scripts", deb)
            expect((done.stderr, done.returncode)).to_equal(("", 0))
            expect(done.stdout.index("#!/bin/sh") < done.stdout.index("OK")).to_equal(
                True
            )
            expect("deb-systemd-invoke try-restart" in done.stdout).to_equal(True)
            expect(done.stdout.rstrip().endswith("maintainer scripts OK")).to_equal(
                True
            )

    def test_a_build_on_github_says_on_the_page_of_the_run_what_was_wrong(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as folder:
            top = pathlib.Path(folder)
            _write_scripts(top / "scripts")
            (top / "problems").write_text("ERROR: postinst: one\nERROR: prerm: two\n")
            done = subprocess.run(
                [
                    "bash",
                    "-c",
                    f'source "{SCRIPT}" --lib; tell_github "$1" "$2"',
                    "bash",
                    str(top / "scripts"),
                    str(top / "problems"),
                ],
                capture_output=True,
                text=True,
                cwd=ROOT,
            )
            lines = done.stdout.splitlines()
            expect((done.returncode, done.stderr, len(lines))).to_equal((0, "", 2))
            expect(lines[0]).to_equal(
                "::error title=maintainer scripts::"
                "ERROR: postinst: one | ERROR: prerm: two | "
            )
            expect(
                lines[1].startswith("::notice title=what debhelper made::")
            ).to_equal(True)
            expect("postinst:" in lines[1] and "try-restart" in lines[1]).to_equal(True)
            expect("prerm:" in lines[1] and "postrm:" in lines[1]).to_equal(True)

    def test_github_is_told_only_when_the_check_fails_there(self) -> None:
        body = SCRIPT.read_text().split("check_scripts() {", 1)[1].split("\n}\n", 1)[0]
        expect('[ -n "${GITHUB_ACTIONS:-}" ]' in body).to_equal(True)
        expect(body.index('"$status" -ne 0') < body.index("tell_github")).to_equal(True)


def _printed(text: str) -> list[str]:
    """What each echo of a maintainer script prints: the quotes around $USER
    and the uid get a plausible value."""
    lines = re.findall(r'^\s*echo "(.*?)"(?: >&2)?$', text, re.M)
    return [
        line.replace('\\"$USER\\"', '"meepearl"').replace("$uid", "1001")
        for line in lines
    ]


# What starts, restarts or enables something by systemctl, service or
# invoke-rc.d (deb-systemd-helper and deb-systemd-invoke are other commands).
_STARTS_BY_ANOTHER_WAY: re.Pattern[str] = re.compile(
    r"(^|[^-A-Za-z0-9])(systemctl|service|invoke-rc\.d)\s.*(start|restart|enable)(\s|$)"
)


def _starts_another_way(text: str) -> list[str]:
    """The lines of a postinst that start, restart or enable something other
    than by our `deb-systemd-invoke try-restart meepearl.service` line (which
    the pattern does not match) and the comments."""
    return [
        line
        for line in text.splitlines()
        if _STARTS_BY_ANOTHER_WAY.search(line) and not line.lstrip().startswith("#")
    ]


class MaintainerScriptTest(TestCase):
    def test_the_installation_does_not_trace_every_command(self) -> None:
        # set -x would write each command, with its values, into the
        # output of the installation.
        script = DEBIAN / "meepearl.postinst"
        expect("set -x" in script.read_text()).to_equal(False)
        for command in (["sh", "-n"], ["shellcheck", "-s", "sh"]):
            done = subprocess.run(
                [*command, str(script)], capture_output=True, text=True
            )
            expect((command, done.stdout, done.returncode)).to_equal((command, "", 0))

    def test_a_removal_stops_everything_and_an_upgrade_nothing(self) -> None:
        text = (DEBIAN / "meepearl.prerm").read_text()
        said: list[str] = []
        with tempfile.TemporaryDirectory() as folder:
            here = pathlib.Path(folder)
            calls = here / "calls"
            stub = here / "deb-systemd-invoke"
            stub.write_text(f'#!/bin/sh\necho "$*" >> "{calls}"\nexit 1\n')
            stub.chmod(0o755)
            script = here / "prerm"
            script.write_text(text.replace("/run/systemd/system", folder))
            for arguments, stops in (
                (["upgrade", "2.0.1"], 0),
                (["failed-upgrade", "2.0.0"], 0),
                (["deconfigure", "in-favour", "x", "1"], 0),
                (["remove", "in-favour", "x", "1"], 0),
                (["remove"], 1),
            ):
                calls.write_text("")
                done = subprocess.run(
                    ["sh", str(script), *arguments],
                    env={"PATH": f"{folder}:/usr/bin:/bin"},
                )
                said = calls.read_text().splitlines()
                # One that does not stop does not keep the package from going.
                expect((arguments, done.returncode, len(said))).to_equal(
                    (arguments, 0, stops)
                )
        for unit in (_MAIN, _GADGET, _ACME_TIMER, _ACME_SERVICE, _FIREWALL):
            expect((unit, unit in said[0].split())).to_equal((unit, True))
        # The order is that of the units: the drive is there before Meepearl.
        gadget = (DEBIAN / "meepearl.meepearl-usb-gadget.service").read_text()
        expect("Before=meepearl.service\n" in gadget).to_equal(True)
        checked = subprocess.run(
            ["shellcheck", "-s", "sh", str(DEBIAN / "meepearl.prerm")]
        )
        expect(checked.returncode).to_equal(0)

    def test_the_rpm_stops_them_on_a_removal_only(self) -> None:
        spec = (ROOT / "dist" / "rpm" / "meepearl.spec").read_text()
        gone = spec.split("%preun\n", 1)[1].split("\n\n", 1)[0].splitlines()
        # systemd's own: `disable --now`, when no version is left.
        expect(gone).to_equal([f"%systemd_preun {one}" for one in (_MAIN, _GADGET)])

    def test_a_new_installation_enables_and_starts_nothing(self) -> None:
        rules = (DEBIAN / "rules").read_text().splitlines()
        expect(
            "\tdh_installsystemd --no-enable --no-start --no-stop-on-upgrade" in rules
        ).to_equal(True)
        expect(
            "\tdh_installsystemd --name meepearl-usb-gadget --no-start"
            " --no-stop-on-upgrade" in rules
        ).to_equal(True)
        # No other call, which would enable or start by default.
        calls = [line for line in rules if line.strip().startswith("dh_installsystemd")]
        expect(len(calls)).to_equal(7)

    def _postinst(self) -> str:
        return (DEBIAN / "meepearl.postinst").read_text()

    def _after_debhelper(self) -> str:
        return self._postinst().split("#DEBHELPER#", 1)[1]

    def test_an_upgrade_starts_again_only_what_was_running(self) -> None:
        after = self._after_debhelper()
        expect(
            '[ "$1" = configure ] && [ -n "${2:-}" ] && [ -d /run/systemd/system ]'
            in after
        ).to_equal(True)
        reload = after.index("systemctl --system daemon-reload")
        restart = after.index("deb-systemd-invoke try-restart meepearl.service")
        expect(reload < restart).to_equal(True)
        text = self._postinst()
        expect("deb-systemd-invoke start" in text).to_equal(False)
        expect("deb-systemd-invoke restart" in text).to_equal(False)
        for line in text.splitlines():
            if "meepearl" in line and "systemctl" in line:
                expect(
                    (
                        line,
                        any(w in line.split() for w in ("start", "restart", "enable")),
                    )
                ).to_equal((line, False))

    def test_the_postinst_starts_nothing_another_way(self) -> None:
        text = self._postinst()
        expect(_starts_another_way(text)).to_equal([])
        for added in (
            "service meepearl start",
            "systemctl enable meepearl",
            "invoke-rc.d meepearl restart",
        ):
            mutated = text.replace("\nexit 0\n", f"\n  {added}\nexit 0\n")
            expect((added, _starts_another_way(mutated))).to_equal(
                (added, [f"  {added}"])
            )
        chained = "systemctl daemon-reload; systemctl start meepearl"
        mutated = text.replace("\nexit 0\n", f"\n  {chained}\nexit 0\n")
        expect(_starts_another_way(mutated)).to_equal([f"  {chained}"])
        commented = text.replace(
            "\nexit 0\n", "\n  # the service will restart\nexit 0\n"
        )
        expect(_starts_another_way(commented)).to_equal([])

    def test_the_postinst_is_plain_sh(self) -> None:
        script = DEBIAN / "meepearl.postinst"
        expect(self._postinst().startswith("#!/bin/sh\n")).to_equal(True)
        expect("set -x" in self._postinst()).to_equal(False)
        for shell in ("sh", "dash"):
            if shutil.which(shell) is None:
                continue
            done = subprocess.run(
                [shell, "-n", str(script)], capture_output=True, text=True
            )
            expect((shell, done.stderr, done.returncode)).to_equal((shell, "", 0))

    def test_the_postinst_warns_of_an_account_someone_signs_in_with(self) -> None:
        from mariner.config import FIRST_ORDINARY_UID

        text = self._postinst()
        expect(FIRST_ORDINARY_UID).to_equal(1000)
        condition = '[ "$uid" -eq 0 ] || [ "$uid" -ge 1000 ]'
        expect(condition in text).to_equal(True)
        block = text.split(condition, 1)[1].split("\n  fi\n", 1)[0]
        messages = [line for line in block.splitlines() if "echo" in line]
        expect(len(messages) > 0).to_equal(True)
        said = " ".join(" ".join(_printed(block)).split())
        expect(
            'the account "meepearl" (uid 1001) is not the system account this package'
            " makes." in said
        ).to_equal(True)
        expect(
            "This account cannot be renamed from its own session. The simplest is"
            " to install the system again with another account name (on a"
            " Raspberry Pi: prepare the card again), then go through the"
            " installation again." in said
        ).to_equal(True)
        for word in ("usermod", "groupmod", "sudoers", "Rename", "reinstall"):
            expect((word, word in said)).to_equal((word, False))
        for line in messages:
            expect((line, line.rstrip().endswith(">&2"))).to_equal((line, True))
        expect("exit" in block).to_equal(False)

    def test_every_line_the_postinst_prints_fits_in_80_columns(self) -> None:
        printed = _printed(self._postinst())
        expect(len(printed) >= 5).to_equal(True)
        for text in printed:
            expect((text, len(text) <= 80)).to_equal((text, True))

    def test_a_new_installation_says_how_to_finish(self) -> None:
        text = self._postinst()
        hint = text.split('if [ -z "${2:-}" ]; then\n', 1)[1].split("\n  else\n", 1)[0]
        expect("sudo meepearl-setup-pi" in hint).to_equal(True)

    def test_an_upgrade_without_a_password_says_how_to_choose_one(self) -> None:
        text = self._postinst()
        line = "meepearl: to choose Meepearl's password: sudo meepearl set-password"
        expect(text.count(line)).to_equal(1)
        before, after = text.split('if [ -z "${2:-}" ]; then', 1)
        hint, rest = after.split("\n  else\n", 1)
        # Not in the new-installation branch, but in its else.
        expect(line in hint).to_equal(False)
        branch = rest.split("\n  fi\n", 1)[0]
        expect(line in branch).to_equal(True)
        condition = branch.split(line, 1)[0]
        expect("[ ! -e /var/lib/meepearl/password ]" in condition).to_equal(True)
        expect("[ ! -L /var/lib/meepearl/password ]" in condition).to_equal(True)
        expect(condition.lstrip().startswith("if ")).to_equal(True)
        message = line.lower()
        for word in ("anyone", "visitor", "open", "without a password", "exposed"):
            expect((word, word in message)).to_equal((word, False))

    def test_configure_is_given_the_arguments(self) -> None:
        expect('configure "$@"' in self._postinst()).to_equal(True)


ACME_SERVICE: pathlib.Path = DEBIAN / "meepearl.meepearl-acme-renew.service"
ACME_TIMER: pathlib.Path = DEBIAN / "meepearl.meepearl-acme-renew.timer"
ACME_WRAPPER: pathlib.Path = ROOT / "dist" / "scripts" / "acme-certificate"


def _unit(path: pathlib.Path) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read(path)
    return parser


class CertificateRenewalUnitsTest(TestCase):
    """The daily look at the certificate: shipped, never switched on by the
    package, and never able to pull Meepearl in."""

    def test_the_service_runs_the_renewal_once_and_ends(self) -> None:
        service = _unit(ACME_SERVICE)["Service"]
        expect(service["Type"]).to_equal("oneshot")
        expect(service["ExecStart"]).to_equal(
            "/usr/lib/meepearl/acme-certificate renew"
        )

    def test_the_service_runs_as_root_because_it_reads_what_only_root_reads(
        self,
    ) -> None:
        # The login and password of the DNS provider are in files only root
        # can read: no User= here, unlike the unit of Meepearl.
        service = _unit(ACME_SERVICE)["Service"]
        expect("User" in service).to_equal(False)
        expect("Group" in service).to_equal(False)

    def test_the_service_is_kept_from_what_it_has_no_use_for(self) -> None:
        service = _unit(ACME_SERVICE)["Service"]
        for setting in (
            "NoNewPrivileges",
            "PrivateTmp",
            "PrivateDevices",
            "ProtectHome",
            "ProtectKernelTunables",
            "ProtectKernelModules",
            "ProtectKernelLogs",
            "ProtectControlGroups",
            "ProtectClock",
            "ProtectHostname",
            "RestrictNamespaces",
            "RestrictRealtime",
            "RestrictSUIDSGID",
            "LockPersonality",
            "MemoryDenyWriteExecute",
        ):
            expect((setting, service[setting])).to_equal((setting, "true"))
        expect(service["ProtectSystem"]).to_equal("strict")
        expect(service["RestrictAddressFamilies"]).to_equal("AF_INET AF_INET6 AF_UNIX")
        expect(service["SystemCallArchitectures"]).to_equal("native")
        expect(service["SystemCallFilter"]).to_equal("@system-service")
        expect(service["CapabilityBoundingSet"]).to_equal("CAP_CHOWN")

    def test_the_service_writes_only_where_the_certificate_goes_and_its_own_folder(
        self,
    ) -> None:
        service = _unit(ACME_SERVICE)["Service"]
        # The dash: the folder may not exist yet.
        expect(service["ReadWritePaths"]).to_equal("-/etc/meepearl/tls")
        expect(service["StateDirectory"]).to_equal("meepearl-acme")
        expect(service["StateDirectoryMode"]).to_equal("0700")
        expect(service["UMask"]).to_equal("0077")

    def test_the_service_gives_way_to_the_printer_and_the_page(self) -> None:
        service = _unit(ACME_SERVICE)["Service"]
        expect(service["Nice"]).to_equal("10")
        expect(service["IOSchedulingClass"]).to_equal("idle")
        expect(service["CPUWeight"]).to_equal("20")
        expect(service["MemoryMax"]).to_equal("200M")

    def test_the_service_waits_for_the_network_and_for_a_set_up_to_renew(
        self,
    ) -> None:
        unit = _unit(ACME_SERVICE)["Unit"]
        expect(unit["Wants"]).to_equal("network-online.target")
        expect(unit["After"]).to_equal("network-online.target")
        expect(unit["ConditionPathExists"]).to_equal("/etc/meepearl-acme/renew.conf")

    def test_the_service_has_no_install_section(self) -> None:
        # Only the timer is ever switched on.
        expect(_unit(ACME_SERVICE).has_section("Install")).to_equal(False)

    def test_the_timer_looks_daily_at_a_random_time_and_catches_up(self) -> None:
        parser = _unit(ACME_TIMER)
        timer = parser["Timer"]
        expect(timer["OnCalendar"]).to_equal("daily")
        expect(timer["RandomizedDelaySec"]).to_equal("6h")
        expect(timer["Persistent"]).to_equal("true")
        expect(parser["Install"]["WantedBy"]).to_equal("timers.target")

    def test_neither_unit_can_pull_mariner_in_or_hold_it_back(self) -> None:
        for path in (ACME_SERVICE, ACME_TIMER):
            parser = _unit(path)
            for section in parser.sections():
                for key in (
                    "Wants",
                    "Requires",
                    "Requisite",
                    "BindsTo",
                    "Before",
                    "After",
                    "PartOf",
                    "Also",
                    "Upholds",
                    "Conflicts",
                    "OnSuccess",
                    "OnFailure",
                ):
                    value = parser[section].get(key, "")
                    expect((path.name, key, "meepearl.service" in value)).to_equal(
                        (path.name, key, False)
                    )

    def test_the_descriptions_say_what_they_do_and_no_more(self) -> None:
        expect(_unit(ACME_SERVICE)["Unit"]["Description"]).to_equal(
            "Renewal of the certificate of Meepearl's public name"
        )
        expect(_unit(ACME_TIMER)["Unit"]["Description"]).to_equal(
            "Daily look at the certificate of Meepearl's public name"
        )

    def test_the_debian_package_does_not_install_them_by_the_list_of_files(
        self,
    ) -> None:
        # dh_installsystemd puts them in place, from their names.
        installed = (DEBIAN / "meepearl.install").read_text()
        expect("acme-renew" in installed).to_equal(False)


class GadgetMountTest(TestCase):
    """How the script of the USB drive mounts it. Every program it calls is a
    stand-in: the folder of these is the whole of its PATH."""

    def test_the_drive_takes_names_with_accents(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            programs = pathlib.Path(folder)
            for name, body in {
                "mountpoint": "exit 1",
                "losetup": 'if [ "$1" = -j ]; then echo "/dev/loop9: []"; fi',
                "cut": "echo /dev/loop9",
                "id": "echo 993",
                "mount": f'printf "%s\\n" "$@" > {folder}/mounted',
                "modprobe": "exit 0",
            }.items():
                program = programs / name
                program.write_text(f"#!/bin/bash\n{body}\n")
                program.chmod(0o755)
            done = subprocess.run(
                ["/bin/bash", str(DEBIAN.parent / "scripts" / "gadget-start")],
                env={"PATH": folder},
                capture_output=True,
                text=True,
            )
            expect((done.returncode, done.stderr)).to_equal((0, ""))
            asked = (programs / "mounted").read_text().splitlines()
        expect(asked[:2] + asked[-2:]).to_equal(
            ["-t", "vfat", "/dev/loop9", "/mnt/usb_share"]
        )
        options = asked[asked.index("-o") + 1].split(",")
        expect("utf8" in options).to_equal(True)
        expect("uid=993" in options and "gid=993" in options).to_equal(True)


class CertificateWrapperShippedTest(TestCase):
    """The program the timer runs is in the package, executable, and the
    package puts the timer's units where systemd reads them."""

    def test_the_wrapper_is_a_bash_script_that_can_be_run_and_is_clean(self) -> None:
        text = ACME_WRAPPER.read_text()
        expect(text.startswith("#!/bin/bash\n")).to_equal(True)
        expect("set -euo pipefail\n" in text.splitlines(keepends=True)).to_equal(True)
        for command in (["bash", "-n"], ["shellcheck"]):
            done = subprocess.run(
                [*command, str(ACME_WRAPPER)], capture_output=True, text=True
            )
            expect((command, done.stdout, done.returncode)).to_equal((command, "", 0))

    def test_the_debian_package_installs_it_next_to_the_gadget_scripts(self) -> None:
        installed = (DEBIAN / "meepearl.install").read_text().splitlines()
        expect("scripts/acme-certificate usr/lib/meepearl/" in installed).to_equal(True)
        expect(installed.count("scripts/gadget-start usr/lib/meepearl/")).to_equal(1)

    def test_it_is_made_executable_by_the_rules(self) -> None:
        rules = (DEBIAN / "rules").read_text().splitlines()
        expect(
            "\tchmod 0755 debian/meepearl/usr/lib/meepearl/acme-certificate" in rules
        ).to_equal(True)

    def test_the_units_of_the_renewal_are_installed_but_never_enabled_or_started(
        self,
    ) -> None:
        rules = (DEBIAN / "rules").read_text().splitlines()
        calls = [line for line in rules if line.strip().startswith("dh_installsystemd")]
        expect(len(calls)).to_equal(7)
        expect(calls[2]).to_equal(
            "\tdh_installsystemd --name meepearl-acme-renew --no-enable --no-start"
            " --no-stop-on-upgrade"
        )

    def test_the_check_of_the_contents_wants_the_units_and_the_wrapper(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            wanted: Dict[str, Optional[str]] = {
                "etc/meepearl/config.toml": "",
                "etc/meepearl/config.d": None,
                "opt/venvs/meepearl/dist/index.html": "",
                "opt/venvs/meepearl/dist/assets/index-Q-zpu2Rs.js.gz": "",
                PROFILE: "",
                "usr/lib/meepearl/take-over": "",
                "opt/venvs/meepearl/dist/guide/en/contents.json": "",
                "opt/venvs/meepearl/dist/guide/en/contents.json.gz": "",
                "opt/venvs/meepearl/dist/guide/fr/contents.json": "",
                "lib/systemd/system/meepearl.service": "",
                "usr/sbin/meepearl-setup-pi": "",
                RULE_PLACE: "",
                UPDATE_RULE_PLACE: "",
                **FIREWALL_PLACES,
            }
            expected = {
                "meepearl-acme-renew.service": "lib/systemd/system/",
                "meepearl-acme-renew.timer": "usr/lib/systemd/system/",
                "acme-certificate": "usr/lib/meepearl/",
            }
            for index, (name, where) in enumerate(expected.items()):
                without = {**wanted}
                for other, other_where in expected.items():
                    if other != name:
                        without[other_where + other] = ""
                deb = _make_deb(pathlib.Path(folder) / f"without{index}", without, {})
                done = _check("check_contents", deb)
                expect((name, done.returncode)).to_equal((name, 1))
                expect((name, name.replace(".", "\\.") in done.stderr)).to_equal(
                    (name, True)
                )
            everything = {**wanted}
            for name, where in expected.items():
                everything[where + name] = ""
            deb = _make_deb(pathlib.Path(folder) / "with", everything, {})
            expect(_check("check_contents", deb).returncode).to_equal(0)


FIREWALL_LOAD: pathlib.Path = ROOT / "dist" / "scripts" / "firewall-load"
FIREWALL_UNIT: pathlib.Path = DEBIAN / "meepearl.meepearl-firewall.service"
FIREWALL_UNDO: pathlib.Path = DEBIAN / "meepearl.meepearl-firewall-undo.service"


class FirewallShippedTest(TestCase):
    """The program that loads Meepearl's firewall and its two units come with
    the package, and nothing in it enables or starts them: only the owner's
    set-up command will."""

    def test_the_debian_package_installs_the_program_next_to_the_others(
        self,
    ) -> None:
        installed = (DEBIAN / "meepearl.install").read_text().splitlines()
        expect(installed.count("scripts/firewall-load usr/lib/meepearl/")).to_equal(1)
        expect(FIREWALL_LOAD.is_file()).to_equal(True)

    def test_the_debian_package_does_not_install_the_units_by_the_list_of_files(
        self,
    ) -> None:
        installed = (DEBIAN / "meepearl.install").read_text()
        expect("meepearl-firewall" in installed).to_equal(False)

    def test_it_is_made_executable_by_the_rules(self) -> None:
        rules = (DEBIAN / "rules").read_text().splitlines()
        expect(
            "\tchmod 0755 debian/meepearl/usr/lib/meepearl/firewall-load" in rules
        ).to_equal(True)
        # Inside the rule that follows dh_fixperms, which would reset it.
        text = (DEBIAN / "rules").read_text()
        rule = text.split("override_dh_fixperms:", 1)[1].split("\n\n", 1)[0]
        expect("firewall-load" in rule).to_equal(True)

    def test_each_unit_has_its_own_call_of_debhelper_that_neither_enables_nor_starts(
        self,
    ) -> None:
        # One --name covers the files of one base name (the timer and the
        # service of the renewal); the undo unit has another, so it has a
        # call of its own.
        rules = (DEBIAN / "rules").read_text().splitlines()
        calls = [line for line in rules if line.strip().startswith("dh_installsystemd")]
        for name in (
            "meepearl-firewall",
            "meepearl-firewall-undo",
            "meepearl-update",
            "meepearl-update-resume",
        ):
            expect(
                (
                    name,
                    f"\tdh_installsystemd --name {name} --no-enable --no-start"
                    " --no-stop-on-upgrade" in calls,
                )
            ).to_equal((name, True))
        expect(len(calls)).to_equal(7)
        for line in calls[2:]:
            for flag in ("--no-enable", "--no-start", "--no-stop-on-upgrade"):
                expect((line, flag in line)).to_equal((line, True))

    def test_the_package_recommends_nftables_without_requiring_it(self) -> None:
        expect("nftables" in _control_field("Recommends").split(", ")).to_equal(True)
        expect("polkitd" in _control_field("Recommends").split(", ")).to_equal(True)
        expect("nftables" in _control_field("Depends")).to_equal(False)

    def test_the_check_of_the_contents_wants_the_program_and_both_units(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            wanted: Dict[str, Optional[str]] = {
                "etc/meepearl/config.toml": "",
                "etc/meepearl/config.d": None,
                "opt/venvs/meepearl/dist/index.html": "",
                "opt/venvs/meepearl/dist/assets/index-Q-zpu2Rs.js.gz": "",
                PROFILE: "",
                "usr/lib/meepearl/take-over": "",
                "opt/venvs/meepearl/dist/guide/en/contents.json": "",
                "opt/venvs/meepearl/dist/guide/en/contents.json.gz": "",
                "opt/venvs/meepearl/dist/guide/fr/contents.json": "",
                "lib/systemd/system/meepearl.service": "",
                "usr/sbin/meepearl-setup-pi": "",
                RULE_PLACE: "",
                UPDATE_RULE_PLACE: "",
                **ACME_PLACES,
            }
            for index, (place, _) in enumerate(FIREWALL_PLACES.items()):
                without = {**wanted}
                without.update(
                    {other: "" for other in FIREWALL_PLACES if other != place}
                )
                deb = _make_deb(pathlib.Path(folder) / f"without{index}", without, {})
                done = _check("check_contents", deb)
                name = place.rsplit("/", 1)[1]
                expect((name, done.returncode)).to_equal((name, 1))
                expect((name, name.replace(".", "\\.") in done.stderr)).to_equal(
                    (name, True)
                )
            # The service is not the undo unit, nor the other way round.
            confused = {**wanted, **FIREWALL_PLACES}
            del confused["usr/lib/systemd/system/meepearl-firewall-undo.service"]
            confused["usr/lib/systemd/system/meepearl-firewall.service"] = ""
            del confused["lib/systemd/system/meepearl-firewall.service"]
            deb = _make_deb(pathlib.Path(folder) / "confused", confused, {})
            done = _check("check_contents", deb)
            expect(done.returncode).to_equal(1)
            expect("meepearl-firewall-undo" in done.stderr).to_equal(True)
            deb = _make_deb(
                pathlib.Path(folder) / "with", {**wanted, **FIREWALL_PLACES}, {}
            )
            expect(_check("check_contents", deb).returncode).to_equal(0)

    def test_the_units_are_the_two_the_helper_and_the_packaging_speak_of(
        self,
    ) -> None:
        unit = _unit(FIREWALL_UNIT)
        undo = _unit(FIREWALL_UNDO)
        expect(unit["Install"]["WantedBy"]).to_equal("multi-user.target")
        expect(undo.has_section("Install")).to_equal(False)
        for parser in (unit, undo):
            expect(
                parser["Service"]["ExecStart"].startswith(
                    "/usr/lib/meepearl/firewall-load"
                )
            ).to_equal(True)


class DocsPagesWorkflowTest(TestCase):
    """The guide is published to GitHub Pages by a workflow that does
    nothing else: from the default branch alone, with the right to publish
    held by the one job that does."""

    def _document(self) -> Dict[Any, Any]:
        import yaml

        return yaml.safe_load(_workflow("docs-pages.yaml"))

    def test_it_runs_for_a_change_to_the_guide_on_master_or_by_hand(self) -> None:
        document = self._document()
        triggers = document.get("on", document.get(True))
        expect(sorted(triggers)).to_equal(["push", "workflow_dispatch"])
        expect(triggers["push"]["branches"]).to_equal(["master"])
        expect(triggers["push"]["paths"]).to_equal(
            ["docs/**", ".github/workflows/docs-pages.yaml"]
        )

    def test_by_hand_it_runs_from_master_alone(self) -> None:
        # "Run workflow" offers any branch: the jobs refuse all but master.
        for name, job in self._document()["jobs"].items():
            expect((name, job["if"])).to_equal(
                (name, "github.ref == 'refs/heads/master'")
            )

    def test_only_the_job_that_publishes_may_publish(self) -> None:
        document = self._document()
        expect(document["permissions"]).to_equal({})
        expect(sorted(document["jobs"])).to_equal(["build-pages", "deploy-pages"])
        expect(document["jobs"]["build-pages"]["permissions"]).to_equal(
            {"contents": "read"}
        )
        expect(document["jobs"]["deploy-pages"]["permissions"]).to_equal(
            {"pages": "write", "id-token": "write"}
        )
        expect(document["jobs"]["deploy-pages"]["needs"]).to_equal("build-pages")
        expect(document["jobs"]["deploy-pages"]["environment"]["name"]).to_equal(
            "github-pages"
        )

    def test_it_builds_both_trees_as_the_checks_do_and_publishes_them(self) -> None:
        steps = self._document()["jobs"]["build-pages"]["steps"]
        commands = [one["run"] for one in steps if "run" in one]
        expect(commands).to_equal(
            [
                "python -m pip install -r docs/requirements.txt",
                "sphinx-build -b html -n -W --keep-going docs _site",
                "sphinx-build -b html -n -W --keep-going docs/fr _site/fr",
            ]
        )
        uploads = [
            one for one in steps if "upload-pages-artifact" in one.get("uses", "")
        ]
        expect(len(uploads)).to_equal(1)
        expect(uploads[0]["with"]["path"]).to_equal("_site")

    def test_nothing_of_a_run_is_taken_from_an_expression(self) -> None:
        # What a run line contains is a command; an expression there is a
        # value somebody else chose, read as part of it.
        for job in self._document()["jobs"].values():
            for step in job["steps"]:
                expect(("${{" in step.get("run", ""), step.get("run"))).to_equal(
                    (False, step.get("run"))
                )

    def test_the_actions_it_uses_are_those_that_publish_pages(self) -> None:
        text = _workflow("docs-pages.yaml")
        for action in (
            "actions/checkout@",
            "actions/setup-python@",
            "actions/upload-pages-artifact@",
            "actions/deploy-pages@",
        ):
            expect((action, f"uses: {action}" in text)).to_equal((action, True))


class ProfilesTest(TestCase):
    def test_the_profiles_go_in_the_wheel_and_the_sdist(self) -> None:
        # They are outside `mariner/`, the module, which is all that Poetry
        # packs by itself. Every package and the image are made of these two.
        from mariner.server import profiles

        folder = profiles._SHIPPED
        expect(folder).to_equal(ROOT / "meepearl" / "profiles")
        project = tomllib.loads((ROOT / "pyproject.toml").read_text())
        (packed,) = [
            one
            for one in project["tool"]["poetry"]["include"]
            if one["path"] == "meepearl/profiles/*.toml"
        ]
        expect(sorted(packed["format"])).to_equal(["sdist", "wheel"])
        expect(set(ROOT.glob(packed["path"]))).to_equal(set(folder.iterdir()))
        expect(len(list(folder.iterdir())) >= 13).to_equal(True)
        left_out = (ROOT / ".dockerignore").read_text().split()
        expect([one for one in left_out if "meepearl" in one]).to_equal([])
