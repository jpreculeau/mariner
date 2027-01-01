"""``meepearl``: start Meepearl, or set or clear its password, its
one-time code or its access keys.

The commands about the password, the code and the keys are for whoever has the
computer in hand. They work on the folder the service keeps its password in, without
loading the server.
"""

import errno
import getpass
import json
import os
import pwd
import secrets
import stat
import sys
import time
from typing import Callable, Dict, List, Optional, Tuple, Union

from mariner import config, internet_check, passwords, totp, webauthn
from mariner.own_version import own_version

_USAGE = """usage: meepearl                  start Meepearl
       meepearl set-password     choose Meepearl's password, typed here
       meepearl reset-password   clear a password that is lost: the next
                                 visit to Meepearl's page chooses one
       meepearl set-code         set up the one-time code asked, besides
                                 the password, from the Internet
       meepearl reset-code       do away with it: nobody then signs in
                                 from the Internet
       meepearl reset-passkeys   remove every access key, and the setting that
                                 accepts only them from the Internet
       meepearl check-internet   look, without changing anything, at what is left
                                 to do to be reached from the Internet
       meepearl --version        say which version this is"""


def _serve() -> None:
    from mariner.server import main as serve

    serve()


def _for_the_service() -> bool:
    """Whether the commands act for the installed service: as root or as its account."""
    return config.runs_for_the_service(os.geteuid(), config.service_uid())


def _fallbacks() -> List[str]:
    """The spare folders: none where the commands act for the installed service."""
    return config.state_fallbacks(_for_the_service())


def _folders() -> List[str]:
    """The folders Meepearl may keep its password in, the first first.

    The one the configuration names, then the one it falls back on in
    the home of its account when it cannot make that one: where it is
    run by hand rather than as a service.
    """
    return [
        os.path.expanduser(one) for one in [config.get_state_directory()] + _fallbacks()
    ]


def _reset_password() -> int:
    def nothing(folders: List[str], shut: bool) -> None:
        print(f"No password was set (looked in {' and '.join(folders)}).")
        if shut:
            # Said by what follows: nobody chooses a password in a page that
            # stays shut, and set-password would not write there either.
            return
        print("Open Meepearl's page to choose one, or run: meepearl set-password")
        print(
            "If Meepearl runs under another account than this one, run this "
            "command as that account."
        )

    def finish(removed: Dict[str, List[str]], read: Optional[str]) -> None:
        if read is None and os.path.lexists(_folders()[0]):
            # Its page stays shut: nobody chooses a password there, and
            # set-password would not write in that folder either.
            return
        print(
            "Until a new one is chosen, whoever opens Meepearl's page first "
            "chooses it. To choose it here instead, run: meepearl set-password"
        )

    return _reset(
        [passwords.KEPT_AS],
        nothing=nothing,
        said=lambda folder, gone: print(f"The password was cleared (in {folder})."),
        failed=_failed_to_remove("The password could not be cleared"),
        finish=finish,
        after=_end_sessions,
        noted_as=_PASSWORD_RESET,
    )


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


_SERVICE_ACCOUNT = "meepearl"


def _runs_under_another_account() -> bool:
    """Whether Meepearl is installed as a service of its own account."""
    try:
        return pwd.getpwnam(_SERVICE_ACCOUNT).pw_uid != os.geteuid()
    except KeyError:
        return False


def _with_sudo() -> str:
    """The words that advise sudo: none for who is an administrator already."""
    return "" if os.geteuid() == 0 else " with sudo"


def _say_the_setup_script_makes_it() -> None:
    """For the service: its set-up script makes the folder and asks for the password."""
    print(f"There is no {_folders()[0]} yet: run sudo meepearl-setup-pi")
    print("--only password, which makes it and asks for the password.")


def _mariner_could_make_it() -> bool:
    """Whether Meepearl could make the folder it asks for, as far as this
    command can tell: it can only where it runs under the account Meepearl
    runs under. Under another, what this one cannot make says nothing of
    what the service is given at its start, and the answer is yes."""
    if _service_uid() != os.geteuid():
        return True
    return config.state_directory_can_be_made(_folders()[0])


def _service_uid() -> Optional[int]:
    """The uid of the account Meepearl runs under, or None if it cannot be known.

    The service's account if there is one, else this one: run by hand, Meepearl
    runs under the account of whoever started it. Run as root with no account
    of the service, that is some other account that cannot be told: None.
    """
    try:
        return pwd.getpwnam(_SERVICE_ACCOUNT).pw_uid
    except KeyError:
        pass
    euid = os.geteuid()
    return euid if euid != 0 else None


def _service_owns(folder: str) -> bool:
    """Whether *folder*, if it is there, is one the service would use.

    Without side effects: not reached through a link, a folder, and the
    service's. Where the account of the service cannot be known (see
    ``_service_uid``), whoever owns it.
    """
    folder = os.path.expanduser(folder)
    if os.path.realpath(folder) != os.path.abspath(folder):
        return False
    try:
        status = os.lstat(folder)
    except OSError:
        return False
    if not stat.S_ISDIR(status.st_mode):
        return False
    uid = _service_uid()
    return uid is None or status.st_uid == uid


_ABSENT, _SAFE, _LINK, _OTHER = "absent", "safe", "link", "other"


def _standing(folder: str) -> str:
    """Whether Meepearl's records in *folder* may be looked into and removed.

    ``_ABSENT``: nothing to do (not there, or not a folder). ``_SAFE``: a
    folder Meepearl itself would use. ``_LINK``: there, but reached through a
    link. ``_OTHER``: a folder of an account that is not the service's, nor
    this one's, nor root's when run as root. Not changing anything.

    A folder of the service, of this account, or of root (when run as root)
    cannot have been planted by a lesser account. Where the service's account
    cannot be known (``_service_uid`` is None: root, no service account), the
    owner says nothing: whoever owns it is accepted, and the link test is the
    guard, also for a fallback under a home: it is that account's own folder,
    where its stale records are what is to be cleared.

    Raises PermissionError where this account may not look.
    """
    folder = os.path.expanduser(folder)
    try:
        status = os.lstat(folder)
    except PermissionError:
        raise
    except OSError:
        return _ABSENT
    if os.path.realpath(folder) != os.path.abspath(folder):
        return _LINK
    if not stat.S_ISDIR(status.st_mode):
        return _ABSENT
    service = _service_uid()
    if service is None:
        return _SAFE
    euid = os.geteuid()
    accepted = {service, euid}
    if euid == 0:
        accepted.add(0)
    return _SAFE if status.st_uid in accepted else _OTHER


def _sorted_out(folders: List[str]) -> Tuple[List[str], List[Tuple[str, str]]]:
    """*folders* without repeats, split into those to work in and those left alone."""
    seen: List[str] = []
    for one in folders:
        if os.path.abspath(one) not in [os.path.abspath(old) for old in seen]:
            seen.append(one)
    safe: List[str] = []
    left: List[Tuple[str, str]] = []
    for one in seen:
        standing = _standing(one)
        if standing == _SAFE:
            safe.append(one)
        elif standing != _ABSENT:
            left.append((one, standing))
    # A link to a folder already worked in: all is done there.
    worked_in = {os.path.realpath(one) for one in safe}
    left = [
        (one, standing)
        for one, standing in left
        if not (standing == _LINK and os.path.realpath(one) in worked_in)
    ]
    return safe, left


def _say_left_alone(left: List[Tuple[str, str]], rest_done: bool = False) -> None:
    """Say which folders were left alone; *rest_done*: nothing else went wrong."""
    for folder, standing in left:
        why = (
            "it is reached through a link"
            if standing == _LINK
            else "it belongs to another account"
        )
        print(f"{folder} was left alone: {why}.")
    if left:
        print("If Meepearl's records are there, remove them by hand.")
        if rest_done:
            print("Everything else was done: only that folder was not touched.")


def _used_by_the_service(folder: str) -> bool:
    """Whether the service would use *folder*, or may be given it by this command.

    The same as the server's own test, without its side effects on a
    folder that is there (see ``_service_owns``). One that is not there is
    made, as this account may, and is then the service's.
    """
    folder = os.path.expanduser(folder)
    if os.path.lexists(folder):
        return _service_owns(folder)
    # Made by root, or in a home the service does not read, it would be of
    # no use to the service.
    if os.geteuid() == 0 or _runs_under_another_account():
        return False
    if not config.state_directory_can_be_made(folder):
        return False
    return _made(folder) is not None


def _say_how_to_put_it_right(wanted: str) -> None:
    account = _service_account_name()
    print(f"{wanted} belongs to another account than the one Meepearl")
    print("runs under: Meepearl does not use it, its page stays shut.")
    print("To put it right:")
    print(f"    sudo chown -R {account}:{account} {wanted}")
    print(f"    sudo chmod 700 {wanted}")
    print("then run this command again.")


def _folder_to_write() -> Optional[str]:
    """The folder Meepearl keeps things in, made if this account may.

    The one the server reads: the first that is the service's (see
    ``config.state_directory_to_write``).
    """
    wanted = _folders()[0]
    if os.path.lexists(wanted):
        if os.path.realpath(wanted) != os.path.abspath(wanted):
            # Meepearl does not use it, for where a link could lead, and
            # looks in no other while it is there.
            print(f"{wanted} is reached through a link, which Meepearl does not")
            print("follow: its page stays shut. Name the folder itself under")
            print("[state] in the configuration.")
            return None
        try:
            is_folder = stat.S_ISDIR(os.lstat(wanted).st_mode)
        except OSError:
            is_folder = False
        if not is_folder:
            # Said by what keeps things: it is not a folder.
            return wanted
        if not _used_by_the_service(wanted):
            # Meepearl refuses it and looks in no other while it is there.
            _say_how_to_put_it_right(wanted)
            return None
    return config.state_directory_to_write(_fallbacks(), _used_by_the_service)


def _service_account_name() -> str:
    """The account to give a folder to: never root, which is not the service's."""
    uid = _service_uid()
    if uid is None or uid == 0:
        return _SERVICE_ACCOUNT
    try:
        name = pwd.getpwuid(uid).pw_name
    except KeyError:
        return _SERVICE_ACCOUNT
    return _SERVICE_ACCOUNT if name == "root" else name


def _old_ones(directory: str, names: List[str]) -> List[str]:
    """What is left under *names* in the folders other than *directory*.

    Raises PermissionError where this account may not look.
    """
    safe, _ = _sorted_out(_others(directory))
    return [
        os.path.join(one, name) for one in safe for name in names if _holds(one, name)
    ]


def _others(directory: str) -> List[str]:
    here = os.path.abspath(directory)
    return [one for one in _folders() if os.path.abspath(one) != here]


def _left_alone(directory: str) -> List[Tuple[str, str]]:
    """The other folders that are not worked in, with why.

    Raises PermissionError where this account may not look.
    """
    return _sorted_out(_others(directory))[1]


def _sudo_may_help() -> bool:
    """Whether to say "Run this command with sudo.": not to root."""
    return os.geteuid() != 0


def _what_to_do(error: BaseException) -> str:
    """Sudo only helps a permission error, and not to a command run as root."""
    if isinstance(error, PermissionError) and _sudo_may_help():
        return "Run this command with sudo."
    return "Remove it by hand."


def _refuse_a_file(directory: str, what: str) -> bool:
    """Say, if *directory* is a file, that *what* cannot be kept there."""
    if not _is_not_a_folder(directory):
        return False
    print(f"{what} could not be kept in {directory} ({_NOT_A_FOLDER}).")
    _say_not_kept(_NOT_A_FOLDER)
    return True


def _say_not_kept(problem: Union[str, OSError]) -> None:
    """What to do when nothing could be kept: the record is put in place by the
    last step of ``_keep``, so nothing was changed.

    Sudo only for a refusal of rights, and not to root; else the folder or the
    card is to be put right."""
    if problem == _NOT_A_FOLDER:
        print("Remove it, or name a folder under [state] in the configuration.")
    elif (
        isinstance(problem, OSError)
        and problem.errno in (errno.EACCES, errno.EPERM)
        and _sudo_may_help()
    ):
        print("Run this command with sudo.")
    else:
        print("Free some space or put the folder right, then run this command again.")
    print("Nothing was changed.")


def _cannot_look() -> int:
    print("This account may not look into the folder Meepearl keeps things in.")
    print("Nothing was changed. Run this command with sudo.")
    return 1


def _clear_old_ones(old: List[str], label: str) -> int:
    """Remove what an earlier run left in the other folders; 1 if some is left."""
    left = 0
    for path in old:
        what = "session key" if os.path.basename(path) == "session.key" else label
        try:
            os.unlink(path)
        except FileNotFoundError:
            continue
        except OSError as error:
            left += 1
            print(f"The old {what} could not be removed ({error}):")
            print(f"{path} is still there, in {os.path.dirname(path)}.")
            try:
                is_file = stat.S_ISREG(os.lstat(path).st_mode)
            except OSError:
                is_file = False
            if is_file:
                print("Meepearl would use it again if the folder it uses went away.")
            print(_what_to_do(error))
            continue
        print(f"The old {what} left in {os.path.dirname(path)} was removed.")
    return 1 if left else 0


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
    if directory is None and not _mariner_could_make_it():
        # Starting Meepearl would not make it either.
        print("Nothing was changed.")
        _say_what_mariner_reads(None)
        return 1
    if directory is None:
        if _for_the_service():
            _say_the_setup_script_makes_it()
        else:
            print(f"There is no {_folders()[0]} yet: start Meepearl once first, then")
            print(
                f"run this command again{_with_sudo()}. If Meepearl runs by hand under"
            )
            print("an account of yours, run this command as that account.")
        return 1
    if _refuse_a_file(directory, "The password"):
        return 1
    old_names = [passwords.KEPT_AS, "session.key"]
    try:
        old = _old_ones(directory, old_names)
        left = _left_alone(directory)
    except PermissionError:
        return _cannot_look()
    try:
        first = getpass.getpass("New password for Meepearl: ")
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
        _say_not_kept(problem)
        return 1
    _end_sessions(directory)
    print(f"The password was set (in {directory}).")
    print("Every browser that was signed in has to sign in again.")
    status = _clear_old_ones(old, "password")
    _say_left_alone(left, rest_done=status == 0)
    return 1 if left else status


_NOT_A_FOLDER = "it is not a folder"


def _keep(directory: str, name: str, record: object) -> Union[None, str, OSError]:
    """Keep *record* under *name* in *directory*; why not, if it is not: the
    error, or ``_NOT_A_FOLDER``.

    Everything goes through ONE open descriptor of the folder: the owner is
    read from it, the temporary file is made in it and put in place in it.
    A folder replaced by a link meanwhile changes nothing about where the
    file goes.
    """
    as_root = os.geteuid() == 0
    folder = None
    try:
        try:
            # The folder itself, not what a link of its name leads to.
            folder = os.open(
                os.path.expanduser(directory),
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
            )
        except OSError as error:
            if isinstance(error, NotADirectoryError) or error.errno == errno.ELOOP:
                return _NOT_A_FOLDER
            raise
        owner = os.fstat(folder)
        if not stat.S_ISDIR(owner.st_mode):
            return _NOT_A_FOLDER
        scratch = ".writing-" + secrets.token_hex(8)
        descriptor = os.open(
            scratch,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=folder,
        )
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
            os.replace(scratch, name, src_dir_fd=folder, dst_dir_fd=folder)
        except BaseException:
            try:
                os.unlink(scratch, dir_fd=folder)
            except OSError:
                pass
            raise
    except OSError as error:
        return error
    finally:
        if folder is not None:
            os.close(folder)
    return None


# What mariner.server.journal calls KEPT_AS and names in WHATS: said again here,
# for the commands do not load the server (a test keeps them equal).
_JOURNAL = "sign-ins"
_PASSWORD_RESET = "password_reset_cli"
_CODE_RESET = "code_reset_cli"
_PASSKEYS_RESET = "passkeys_reset_cli"


_JOURNAL_LARGEST: int = 1024 * 1024


def _journal_entries(folder: str) -> Optional[List[Dict[str, object]]]:
    """The entries of the journal kept in *folder*; None if it cannot be read.

    No file is no entry. What is not a list of entries is not touched, nor
    is a file above 1 MiB (the server keeps at most 100 short entries).
    Read through an open descriptor of the folder.
    """
    try:
        directory = os.open(
            os.path.expanduser(folder),
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
        )
    except OSError:
        return None
    try:
        try:
            descriptor = os.open(
                _JOURNAL,
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                dir_fd=directory,
            )
        except FileNotFoundError:
            return []
        except OSError:
            return None
        try:
            status = os.fstat(descriptor)
            if not stat.S_ISREG(status.st_mode) or status.st_size > _JOURNAL_LARGEST:
                return None
            with os.fdopen(descriptor, "rb", closefd=False) as file:
                content = file.read(_JOURNAL_LARGEST + 1)
            if len(content) > _JOURNAL_LARGEST:
                return None
            found = json.loads(content)
        except (OSError, ValueError):
            return None
        finally:
            os.close(descriptor)
    finally:
        os.close(directory)
    if not isinstance(found, list) or not all(isinstance(one, dict) for one in found):
        return None
    return found


def _note_in_journal(folder: str, what: str) -> None:
    """Add a line to the journal of sign-ins kept in *folder*, to be seen in
    the page: said if it cannot be. Never changes the status of the command.

    The line is the shape of the server's own (see ``journal.note``), with
    the terminal for place. Not trimmed: the server does that when it reads.
    """
    entries = _journal_entries(folder)
    if entries is None:
        print(
            "This was not noted in Meepearl's journal of sign-ins: "
            "it could not be read."
        )
        return
    numbers = (one.get("n") for one in entries)
    latest = max([number for number in numbers if isinstance(number, int)] or [0])
    entries.append(
        {
            "at": int(time.time()),
            "what": what,
            "from": "terminal",
            "internet": False,
            "n": latest + 1,
        }
    )
    problem = _keep(folder, _JOURNAL, entries)
    if problem is not None:
        print(f"This was not noted in Meepearl's journal of sign-ins ({problem}).")


_TRIES = 3


def _set_code() -> int:
    directory = _folder_to_write()
    if directory is None:
        print("Nothing was changed.")
        if not os.path.lexists(_folders()[0]):
            if _mariner_could_make_it():
                if _for_the_service():
                    _say_the_setup_script_makes_it()
                else:
                    print(
                        f"There is no {_folders()[0]} yet: start Meepearl once first,"
                    )
                    print(f"then run this command again{_with_sudo()}.")
            else:
                # Starting Meepearl would not make it either.
                _say_what_mariner_reads(None)
        return 1
    if _refuse_a_file(directory, "The code"):
        return 1
    if not os.access(directory, os.W_OK):
        # Said before the phone is given a key that would open nothing.
        print(f"This account may not write into {directory}.")
        print("Run this command with sudo. Nothing was changed.")
        return 1
    try:
        old = _old_ones(directory, [totp.KEPT_AS])
        left = _left_alone(directory)
    except PermissionError:
        return _cannot_look()
    secret = totp.new_secret()
    print("In an application that gives one-time codes (Aegis, FreeOTP,")
    print("Google Authenticator...), add an account with this key:")
    print()
    print(f"    {totp.grouped(secret)}")
    print()
    print("or, on the phone itself, open:")
    print()
    print(f"    {totp.uri(secret, 'Meepearl')}")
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
        print("This is not the current one-time code.")
    if step is None:
        # Else a phone that never took the key in would lock its owner
        # out of the Internet.
        print("Nothing was changed.")
        return 1
    problem = _keep(directory, totp.KEPT_AS, {"secret": secret, "last": step})
    if problem is not None:
        print(f"The code could not be kept in {directory} ({problem}).")
        _say_not_kept(problem)
        return 1
    print(f"The one-time code is set up (in {directory}).")
    print("It is asked, besides the password, when signing in from the Internet.")
    status = _clear_old_ones(old, "one-time code")
    _say_left_alone(left, rest_done=status == 0)
    return 1 if left else status


def _reset_code() -> int:
    def nothing(folders: List[str], shut: bool) -> None:
        print(f"No one-time code was set up (looked in {' and '.join(folders)}).")

    def finish(removed: Dict[str, List[str]], read: Optional[str]) -> None:
        if read is None and os.path.lexists(_folders()[0]):
            # Its page stays shut: said already.
            return
        print("Until another is set up, nobody signs in from the Internet.")

    return _reset(
        [totp.KEPT_AS],
        nothing=nothing,
        said=lambda folder, gone: print(
            f"The one-time code was done away with (in {folder})."
        ),
        failed=_failed_to_remove("The one-time code could not be done away with"),
        finish=finish,
        noted_as=_CODE_RESET,
    )


# What mariner.server.passkeys calls SET_ASIDE_AS and ONLY_AS: said again
# here, for the commands do not load the server (a test keeps them equal).
_SET_ASIDE_AS: str = webauthn.KEPT_AS + ".unreadable"
_ONLY_AS = "access-keys-only"


def _reset_passkeys() -> int:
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

    def nothing(folders: List[str], shut: bool) -> None:
        print(f"No access key was kept (looked in {' and '.join(folders)}).")

    def finish(removed: Dict[str, List[str]], read: Optional[str]) -> None:
        # The sessions are left as they are, as with the one-time code: those
        # opened with a key stop being answered from the Internet by
        # themselves once the key is gone, and at home nothing changes.
        #
        # What is said of the setting and the code is said of the folder
        # Meepearl reads; where it reads none, of what was changed.
        if read is not None:
            says = [read] if _ONLY_AS in removed.get(read, []) else []
        else:
            says = [one for one, gone in removed.items() if _ONLY_AS in gone]
        if read is None and os.path.lexists(_folders()[0]):
            # Its page stays shut, said already: nobody signs in from the
            # Internet there, whatever was removed elsewhere.
            says = []
        if says:
            # Said only of what was changed: with the setting never turned on,
            # the Internet was never kept from the password.
            try:
                has_code: Optional[bool] = any(
                    _holds(one, totp.KEPT_AS) for one in says
                )
            except PermissionError:
                print("Whether a one-time code is set up could not be looked up.")
                has_code = None
            if has_code:
                print(
                    "The password and the one-time code sign in from the "
                    "Internet again."
                )
                # Not looked up: the count of wrong codes is Meepearl's to read.
                print("If too many wrong one-time codes had closed that, sign in")
                print("once from the local network first.")
                print(
                    "Browsers signed out when the setting was turned on stay "
                    "signed out."
                )
            elif has_code is not None:
                print(
                    "From the Internet, the password asks for a one-time code "
                    "as well,"
                )
                print("and none is set up: until it is, nobody signs in from there.")
                print("To set it up, run: meepearl set-code")
        print("The devices keep their own copy of each key: delete it there.")

    return _reset(
        names,
        nothing=nothing,
        said=lambda folder, gone: print(f"The access keys were removed (in {folder})."),
        failed=lambda folder, left, gone, error: _could_not_remove_all(
            folder, names, gone, error
        ),
        finish=finish,
        noted_as=_PASSKEYS_RESET,
    )


def _failed_to_remove(
    message: str,
) -> Callable[[str, List[str], List[str], OSError], None]:
    """What is said of a folder where *message* (a file could not go) happened."""

    def failed(
        directory: str, names: List[str], removed: List[str], error: OSError
    ) -> None:
        print(f"{message} ({error}).")
        try:
            left = [name for name in names if _holds(directory, name)]
        except PermissionError:
            print("What is left could not be looked up.")
        else:
            print(f"What is left, in {directory}: {', '.join(left)}.")
        print(_what_to_do(error))

    return failed


def _reset(
    names: List[str],
    nothing: Callable[[List[str], bool], None],
    said: Callable[[str, List[str]], None],
    failed: Callable[[str, List[str], List[str], OSError], None],
    finish: Callable[[Dict[str, List[str]], Optional[str]], None],
    after: Optional[Callable[[str], None]] = None,
    noted_as: Optional[str] = None,
) -> int:
    """Remove *names* from EVERY folder Meepearl may keep them in.

    One left in a folder Meepearl does not read now would be read again if
    the folder it reads went away. Steps: look into every folder first (one
    that cannot be looked into: nothing is removed anywhere); remove, in the
    order of *names*, in each folder that holds some, going on with the next
    folder when a file cannot go (*failed* says it); say, per folder, what was
    removed (*said*); say which folder Meepearl reads; and, if all went well,
    *finish*. *nothing* says that nothing was set (and is told whether the
    folder Meepearl should read is left alone, so that its page is shut).
    *after* is called with each
    folder emptied of *names*. When some were removed from the folder Meepearl
    reads, *noted_as* is added to the journal of sign-ins there.
    """
    try:
        seen, left = _sorted_out(_folders())
        holding = [one for one in seen if any(_holds(one, name) for name in names)]
    except PermissionError:
        return _cannot_look()
    if not holding:
        looked = [
            one
            for one in _folders()
            if os.path.abspath(one) not in [os.path.abspath(old) for old, _ in left]
            and not _is_not_a_folder(one)
        ]
        wanted = os.path.abspath(_folders()[0])
        shut = _is_not_a_folder(wanted) or any(
            os.path.abspath(one) == wanted for one, _ in left
        )
        if looked:
            nothing(looked, shut)
        if shut:
            # Why its page is shut, and what to do, not "remove them by hand".
            _say_what_mariner_reads(None)
        _say_left_alone(
            [(one, why) for one, why in left if os.path.abspath(one) != wanted]
        )
        return 1 if left or shut else 0
    removed: Dict[str, List[str]] = {}
    stopped = 0
    for directory in holding:
        gone: List[str] = []
        for name in names:
            try:
                if not _holds(directory, name):
                    continue
                os.unlink(os.path.join(directory, name))
            except FileNotFoundError:
                continue
            except OSError as error:
                failed(directory, names, gone, error)
                stopped += 1
                break
            gone.append(name)
        else:
            if after is not None:
                after(directory)
            said(directory, gone)
        removed[directory] = gone
    read = config.state_directory_to_read(_fallbacks(), _service_owns)
    _say_what_mariner_reads(read)
    if noted_as is not None and read is not None:
        for directory, gone in removed.items():
            if gone and os.path.abspath(directory) == os.path.abspath(read):
                _note_in_journal(directory, noted_as)
    # The first folder, where Meepearl reads none, is told by what was said
    # of what Meepearl reads, which says what to do: not said twice.
    wanted = os.path.abspath(_folders()[0])
    to_say = [
        (one, standing)
        for one, standing in left
        if not (read is None and os.path.abspath(one) == wanted)
    ]
    if stopped:
        _say_left_alone(to_say)
        return 1
    finish(removed, read)
    _say_left_alone(to_say, rest_done=True)
    return 1 if left or (read is None and os.path.lexists(wanted)) else 0


def _is_not_a_folder(path: str) -> bool:
    """Whether *path* is there, is not reached through a link, and is not a folder."""
    try:
        status = os.lstat(path)
    except OSError:
        return False
    if os.path.realpath(path) != os.path.abspath(path):
        return False
    return not stat.S_ISDIR(status.st_mode)


def _say_what_mariner_reads(read: Optional[str]) -> None:
    """Say which folder Meepearl reads: never makes one."""
    if read is not None:
        print(f"Meepearl reads {read}.")
        return
    wanted = _folders()[0]
    if os.path.lexists(wanted):
        if os.path.realpath(wanted) != os.path.abspath(wanted):
            print(f"{wanted} is reached through a link, which Meepearl does not")
            print("follow: its page stays shut. Name the folder itself under")
            print("[state] in the configuration.")
        elif _is_not_a_folder(wanted):
            print(f"{wanted} is not a folder: Meepearl does not use it,")
            print("its page stays shut.")
            print("Remove it, or name a folder under [state] in the configuration.")
        else:
            _say_how_to_put_it_right(wanted)
    elif _service_uid() is None:
        # Root, and no account of the service: whether the folder can be made,
        # and the home it falls back on, are root's, not the server's.
        print("Which folder Meepearl reads cannot be told from here: it depends")
        print("on the account Meepearl runs under.")
    elif config.state_directory_can_be_made(wanted):
        print(f"Meepearl has not made {wanted} yet: nothing is set.")
    else:
        print("Meepearl has no folder to read: nothing is set.")


def _could_not_remove_all(
    directory: str, names: List[str], removed: List[str], error: OSError
) -> None:
    """Say what was not done, as it is: the keys may be gone already."""
    try:
        left = [name for name in names if _holds(directory, name)]
    except PermissionError as lookup:
        print(f"Not everything could be removed ({error}).")
        print("What is left could not be looked up.")
        print(_what_to_do(lookup))
        return
    if not removed:
        print(f"The access keys could not be removed ({error}).")
        print(f"What is left, in {directory}: {', '.join(left)}.")
    else:
        print(f"Not everything could be removed ({error}).")
        print(f"What is left, in {directory}: {', '.join(left)}.")
        if _ONLY_AS in left:
            print("Until the setting is removed, nobody signs in from the Internet.")
    print(_what_to_do(error))


def _end_sessions(directory: str) -> None:
    """Have Meepearl make a new key for sessions at its next start.

    What was signed with the old one, or could be forged from a copy of
    the folder, is then of no use. Sessions end at once all the same:
    they go with the password.
    """
    try:
        os.unlink(os.path.join(directory, "session.key"))
    except OSError:
        pass


def _internet_surroundings() -> internet_check.Surroundings:
    """The real settings and the real ways out, for ``check-internet``.

    Only put together here: nothing is asked of the network, the commands or
    the folders until a check runs, and no check makes anything.
    """
    return internet_check.Surroundings(
        public_name=config.get_public_name(),
        public_port=config.get_public_port(),
        https_port=config.get_https_port(),
        https_enabled=config.get_https_enabled(),
        drop_ins=config.DROP_INS,
        state_folder=config.state_directory_to_read(_fallbacks(), _service_owns),
        exists=os.path.lexists,
        connect=internet_check.real_connect,
        handshake=internet_check.real_handshake,
        resolve=internet_check.real_resolve,
        own_addresses=internet_check.own_addresses_from,
        run=internet_check.real_run,
        now=time.time,
        holds=_holds,
        read_journal=_journal_entries,
    )


def _check_internet() -> int:
    return internet_check.run(_internet_surroundings())


def _say_what_the_settings_passed_over() -> None:
    """Say, before a command, which settings files are not read.

    A drop-in that was skipped may be the one that names the folder the
    command acts on. Meepearl itself says it in its log at start.
    """
    for line in config.passed_over():
        print(line, file=sys.stderr)


def main() -> None:
    arguments = sys.argv[1:]
    if not arguments:
        _serve()
        return
    if arguments == ["--version"]:
        print(f"meepearl {own_version()}")
        return
    _say_what_the_settings_passed_over()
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
    if arguments == ["check-internet"]:
        sys.exit(_check_internet())
    print(_USAGE, file=sys.stderr)
    sys.exit(2)
