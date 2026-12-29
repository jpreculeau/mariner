"""Take from a version of HAP-python what the link to Apple's Home stands on.

    pip download --no-deps HAP-python==<version>
    python dist/take-hap-python.py hap_python-<version>-py3-none-any.whl

HAP-python asks for orjson, which can be made to write past its memory, and for
libraries of cameras that a printer has no use for. So Meepearl keeps the part
it needs, in mariner/vendor/pyhap, and nothing is changed there by hand: this
does it, the same way each time. README.md, there, says what to look at after.
"""

import hashlib
import pathlib
import re
import shutil
import sys
import zipfile

ROOT: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
THERE: pathlib.Path = ROOT / "mariner" / "vendor" / "pyhap"
HERE = "mariner.vendor.pyhap"
JSON = "from mariner.vendor import plain_json as orjson"

# Those loaded by mariner/server/homekit_accessory.py: no camera, no recording,
# no client.
MODULES = (
    "__init__",
    "accessory",
    "accessory_driver",
    "characteristic",
    "connection",
    "const",
    "context",
    "delegates",
    "encoder",
    "errors",
    "hap_crypto",
    "hap_event",
    "hap_handler",
    "hap_protocol",
    "hap_server",
    "hsrp",
    "iid_manager",
    "loader",
    "mdns",
    "params",
    "service",
    "state",
    "tlv",
    "util",
)
RESOURCES = ("characteristics.json", "services.json")
# The licence wants a file that was changed to say so.
CHANGED = f"# Changed for Meepearl by dist/{pathlib.Path(__file__).name}.\n"


def adapted(name: str, source: str) -> str:
    """With what it imports found here, and JSON done by Python itself.

    What it logs keeps the name it had: what is logged under Meepearl's own
    goes in the notes a person sends with a question, and it logs who pairs.
    """
    source = source.replace("getLogger(__name__)", f'getLogger("pyhap.{name}")')
    source = re.sub(r"(?m)^(\s*)from pyhap\b", rf"\1from {HERE}", source)
    source = re.sub(r"(?m)^import orjson$", JSON, source)
    left = re.search(
        r"(?m)^\s*(import (pyhap|orjson)|from orjson)\b.*|.*getLogger\((?!\"pyhap).*",
        source,
    )
    if left is not None:
        raise SystemExit(f"To be looked at by hand: {left.group().strip()}")
    return source


def take(wheel: pathlib.Path) -> None:
    with zipfile.ZipFile(wheel) as taken:
        names = taken.namelist()
        sources = {
            f"{name}.py": taken.read(f"pyhap/{name}.py").decode() for name in MODULES
        }
        others = {
            f"resources/{name}": taken.read(f"pyhap/resources/{name}")
            for name in RESOURCES
        }
        for name in ("LICENSE", "AUTHORS"):
            where = next(n for n in names if n.endswith(f".dist-info/licenses/{name}"))
            others[name] = taken.read(where)
    texts = {name: adapted(name[:-3], text) for name, text in sources.items()}

    shutil.rmtree(THERE / "resources", ignore_errors=True)
    for old in THERE.glob("*.py"):
        old.unlink()
    (THERE / "resources").mkdir(parents=True)
    for name, text in texts.items():
        changed = CHANGED if text != sources[name] else ""
        (THERE / name).write_text(changed + text)
    for name, content in others.items():
        (THERE / name).write_bytes(content)
    fingerprint = hashlib.sha256(wheel.read_bytes()).hexdigest()
    version = wheel.name.split("-")[1]
    # As pip writes it, for the tools that look for known advisories.
    (THERE / "TAKEN_FROM").write_text(
        f"hap-python=={version} --hash=sha256:{fingerprint}\n"
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    take(pathlib.Path(sys.argv[1]))
