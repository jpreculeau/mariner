"""``mariner``: start Mariner, or set or clear its password, its
one-time code or its access keys.

The commands about the password, the code and the keys are for whoever has the
computer in hand. They work on the folder the service keeps its password in, without
loading the server.
"""

import getpass
import json
import os
import pwd
import stat
import sys
import tempfile
import time
from typing import Dict, List, Optional

from mariner import config, passwords, totp, webauthn

_USAGE = """usage: mariner                  start Mariner
       mariner set-password     choose Mariner's password, typed here
       mariner reset-password   clear a password that is lost: the next
                                visit to Mariner's page chooses one
       mariner set-code         set up the one-time code asked, besides
                                the password, from the Internet
       mariner reset-code       do away with it: nobody then signs in
                                from the Internet
       mariner reset-passkeys   remove every access key, and the setting that
                                accepts only them from the Internet"""


def _serve() -> None:
    from mariner.server import main as serve

    serve()


def _folders() -> List[str]:
    """The folders Mariner may keep its password in, the first first.

    The one the configuration names, then the one it falls back on in
    the home of its account when it cannot make that one: where it is
    run by hand rather than as a service.
    """
    return [
        os.path.expanduser(one)
        for one in [config.get_state_directory()] + config.STATE_FALLBACKS
    ]


def _reset_password() -> int:
    folders = _folders()
    try:
        holding = [one for one in folders if _holds_a_password(one)]
    except PermissionError:
        print("This account may not look into the folder Mariner keeps things in.")
        print("Run this command with sudo.")
        return 1
    if not holding:
        print(f"No password was set (looked in {' and '.join(folders)}).")
        print("Open Mariner's page to choose one, or run: mariner set-password")
        print(
            "If Mariner runs under another account than this one, run this "
            "command as that account."
        )
        return 0
    directory = holding[0]
    try:
        os.unlink(passwords.kept_path(directory))
    except OSError as error:
        print(f"The password could not be cleared ({error}).")
        print("Run this command with sudo.")
        return 1
    _end_sessions(directory)
    print(f"The password was cleared (in {directory}).")
    print(
        "Until a new one is chosen, whoever opens Mariner's page first "
        "chooses it. To choose it here instead, run: mariner set-password"
    )
    return 0


def _holds(folder: str, name: str) -> bool:
    """Whether *folder* holds something under *name*.

    Raises PermissionError where this account may not look: that is not
    "nothing there".
    """
    try:
        os.lstat(os.path.join(os.path.expanduser(folder), name))
    except PermissionError:
        raise
    except OSError:
        return False
    return True


def _holds_a_password(folder: str) -> bool:
    return _holds(folder, passwords.KEPT_AS)


_SERVICE_ACCOUNT = "mariner"


def _runs_under_another_account() -> bool:
    """Whether Mariner is installed as a service of its own account."""
    try:
        return pwd.getpwnam(_SERVICE_ACCOUNT).pw_uid != os.geteuid()
    except KeyError:
        return False


def _folder_to_write() -> Optional[str]:
    """The folder Mariner keeps things in, made if this account may."""
    folders = _folders()
    wanted, others = folders[0], folders[1:]
    if os.path.lexists(wanted):
        if os.path.realpath(wanted) != os.path.abspath(wanted):
            # Mariner does not use it, for where a link could lead, and
            # looks in no other while it is there.
            print(f"{wanted} is reached through a link, which Mariner does not")
            print("follow: its page stays shut. Name the folder itself under")
            print("[state] in the configuration.")
            return None
        return wanted
    # As Mariner chooses: the folder it was told when it can be made,
    # else the first of the others that is there or can be.
    may_make = os.geteuid() != 0 and not _runs_under_another_account()
    if config.state_directory_can_be_made(wanted):
        # Made by root, or in a home the service does not read, it would
        # be of no use to the service.
        return _made(wanted) if may_make else None
    for one in others:
        if os.path.lexists(one):
            return one
    if not may_make:
        return None
    for one in others:
        made = _made(one)
        if made is not None:
            return made
    return None


def _made(folder: str) -> Optional[str]:
    try:
        os.makedirs(folder, mode=0o700, exist_ok=True)
    except OSError:
        return None
    return folder


def _set_password() -> int:
    directory = _folder_to_write()
    if directory is None and os.path.lexists(_folders()[0]):
        print("Nothing was changed.")
        return 1
    if directory is None:
        print(f"There is no {_folders()[0]} yet: start Mariner once first, then")
        print("run this command again with sudo. If Mariner runs by hand under")
        print("an account of yours, run this command as that account.")
        return 1
    try:
        first = getpass.getpass("New password for Mariner: ")
        second = getpass.getpass("Again: ")
    except (EOFError, KeyboardInterrupt):
        # Left at the prompt.
        print()
        print("Nothing was changed.")
        return 1
    if first != second:
        print("The two are not the same. Nothing was changed.")
        return 1
    try:
        record = passwords.record_for(first)
    except passwords.PasswordNotAllowed as error:
        print(f"{error.description} Nothing was changed.")
        return 1
    problem = _keep(directory, passwords.KEPT_AS, record)
    if problem is not None:
        print(f"The password could not be kept in {directory} ({problem}).")
        if problem != _NOT_A_FOLDER:
            print("Run this command with sudo.")
        return 1
    _end_sessions(directory)
    print(f"The password was set (in {directory}).")
    print("Every browser that was signed in has to sign in again.")
    return 0


_NOT_A_FOLDER = "it is not a folder"


def _keep(directory: str, name: str, record: Dict[str, object]) -> Optional[str]:
    """Keep *record* under *name* in *directory*; why not, if it is not."""
    as_root = os.geteuid() == 0
    try:
        # The folder itself, not what a link of its name leads to.
        owner = os.lstat(directory)
        if not stat.S_ISDIR(owner.st_mode):
            return _NOT_A_FOLDER
        descriptor, scratch = tempfile.mkstemp(dir=directory, prefix=".writing-")
        try:
            with os.fdopen(descriptor, "wb") as file:
                os.fchmod(file.fileno(), 0o600)
                if as_root:
                    # To the account the folder belongs to, which is the
                    # service's: it does not take a file that is root's.
                    # Before the file is put in place, and by the open
                    # file, not by its name: a link put under that name
                    # meanwhile would hand over whatever it leads to.
                    os.fchown(file.fileno(), owner.st_uid, owner.st_gid)
                file.write(json.dumps(record).encode("ascii"))
                file.flush()
                os.fsync(file.fileno())
            os.replace(scratch, os.path.join(os.path.expanduser(directory), name))
        except BaseException:
            try:
                os.unlink(scratch)
            except OSError:
                pass
            raise
    except OSError as error:
        return str(error)
    return None


_TRIES = 3


def _set_code() -> int:
    directory = _folder_to_write()
    if directory is None:
        print("Nothing was changed.")
        if not os.path.lexists(_folders()[0]):
            print(f"There is no {_folders()[0]} yet: start Mariner once first,")
            print("then run this command again with sudo.")
        return 1
    if not os.access(directory, os.W_OK):
        # Said before the phone is given a key that would open nothing.
        print(f"This account may not write into {directory}.")
        print("Run this command with sudo. Nothing was changed.")
        return 1
    secret = totp.new_secret()
    print("In an application that gives one-time codes (Aegis, FreeOTP,")
    print("Google Authenticator...), add an account with this key:")
    print()
    print(f"    {totp.grouped(secret)}")
    print()
    print("or, on the phone itself, open:")
    print()
    print(f"    {totp.uri(secret, 'Mariner')}")
    print()
    step = None
    for _ in range(_TRIES):
        try:
            typed = input("Code given by the phone: ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        step = totp.step_of(secret, typed, time.time())
        if step is not None:
            break
        print("This is not the code of the moment.")
    if step is None:
        # Else a phone that never took the key in would lock its owner
        # out of the Internet.
        print("Nothing was changed.")
        return 1
    problem = _keep(directory, totp.KEPT_AS, {"secret": secret, "last": step})
    if problem is not None:
        print(f"The code could not be kept in {directory} ({problem}).")
        print("Run this command with sudo.")
        return 1
    print(f"The one-time code is set up (in {directory}).")
    print("It is asked, besides the password, when signing in from the Internet.")
    return 0


def _reset_code() -> int:
    folders = _folders()
    try:
        holding = [one for one in folders if _holds(one, totp.KEPT_AS)]
    except PermissionError:
        print("This account may not look into the folder Mariner keeps things in.")
        print("Run this command with sudo.")
        return 1
    if not holding:
        print(f"No one-time code was set up (looked in {' and '.join(folders)}).")
        return 0
    try:
        os.unlink(os.path.join(holding[0], totp.KEPT_AS))
    except OSError as error:
        print(f"The one-time code could not be done away with ({error}).")
        print("Run this command with sudo.")
        return 1
    print(f"The one-time code was done away with (in {holding[0]}).")
    print("Until another is set up, nobody signs in from the Internet.")
    return 0


# What mariner.server.passkeys calls SET_ASIDE_AS and ONLY_AS: said again
# here, for the commands do not load the server (a test keeps them equal).
_SET_ASIDE_AS = webauthn.KEPT_AS + ".unreadable"
_ONLY_AS = "access-keys-only"


def _reset_passkeys() -> int:
    folders = _folders()
    # The record of keys, the one set aside, and the setting "only access
    # keys from the Internet", in the order they are removed.
    #
    # The setting goes LAST. Stopped between two (the power, a file that
    # cannot be removed), what is left is the setting with no key: nobody
    # signs in from the Internet and the password still works at home, which
    # is shut, not open. The other way round, it would be keys kept with the
    # password allowed again: harmless too, but not the state to leave an
    # interrupted command in.
    names = [webauthn.KEPT_AS, _SET_ASIDE_AS, _ONLY_AS]
    try:
        holding = [one for one in folders if any(_holds(one, name) for name in names)]
    except PermissionError:
        print("This account may not look into the folder Mariner keeps things in.")
        print("Run this command with sudo.")
        return 1
    if not holding:
        print(f"No access key was kept (looked in {' and '.join(folders)}).")
        return 0
    directory = holding[0]
    removed: List[str] = []
    for name in names:
        try:
            if not _holds(directory, name):
                continue
            os.unlink(os.path.join(directory, name))
        except FileNotFoundError:
            continue
        except OSError as error:
            _could_not_remove_all(directory, names, removed, error)
            return 1
        removed.append(name)
    # The sessions are left as they are, as with the one-time code: those
    # opened with a key stop being answered from the Internet by
    # themselves once the key is gone, and at home nothing changes.
    print(f"The access keys were removed (in {directory}).")
    if _ONLY_AS in removed:
        # Said only of what was changed: with the setting never turned on,
        # the Internet was never kept from the password.
        try:
            has_code = _holds(directory, totp.KEPT_AS)
        except PermissionError:
            print("Whether a one-time code is set up could not be looked up.")
            has_code = None
        if has_code:
            print("The password and the one-time code sign in from the Internet again.")
            # Not looked up: the count of wrong codes is Mariner's to read.
            print("If too many wrong one-time codes had closed that, sign in")
            print("once from the local network first.")
        elif has_code is not None:
            print("From the Internet, the password asks for a one-time code as well,")
            print("and none is set up: until it is, nobody signs in from there.")
            print("To set it up, run: mariner set-code")
    print("The devices keep their own copy of each key: delete it there.")
    return 0


def _could_not_remove_all(
    directory: str, names: List[str], removed: List[str], error: OSError
) -> None:
    """Say what was not done, as it is: the keys may be gone already."""
    try:
        left = [name for name in names if _holds(directory, name)]
    except PermissionError:
        print(f"Not everything could be removed ({error}).")
        print("What is left could not be looked up.")
        print("Run this command with sudo.")
        return
    if not removed:
        print(f"The access keys could not be removed ({error}).")
    else:
        print(f"Not everything could be removed ({error}).")
        print(f"What is left, in {directory}: {', '.join(left)}.")
        if _ONLY_AS in left:
            print("Until the setting is removed, nobody signs in from the Internet.")
    print("Run this command with sudo.")


def _end_sessions(directory: str) -> None:
    """Have Mariner make a new key for sessions at its next start.

    What was signed with the old one, or could be forged from a copy of
    the folder, is then of no use. Sessions end at once all the same:
    they go with the password.
    """
    try:
        os.unlink(os.path.join(directory, "session.key"))
    except OSError:
        pass


def main() -> None:
    arguments = sys.argv[1:]
    if not arguments:
        _serve()
        return
    if arguments == ["reset-password"]:
        sys.exit(_reset_password())
    if arguments == ["set-password"]:
        sys.exit(_set_password())
    if arguments == ["set-code"]:
        sys.exit(_set_code())
    if arguments == ["reset-code"]:
        sys.exit(_reset_code())
    if arguments == ["reset-passkeys"]:
        sys.exit(_reset_passkeys())
    print(_USAGE, file=sys.stderr)
    sys.exit(2)
