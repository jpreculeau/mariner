from abc import ABC, abstractmethod


class MarinerException(Exception, ABC):
    @abstractmethod
    def get_title(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def get_description(self) -> str:
        raise NotImplementedError

    def get_http_status(self) -> int:
        return 500

    def get_code(self) -> str:
        """What a client tells this failure from another by, to say it in
        its own words."""
        return "printer_error"


class UnexpectedPrinterResponse(MarinerException):
    def __init__(self, response: str) -> None:
        self.response = response

    def get_title(self) -> str:
        return "Unexpected Printer Response"

    def get_description(self) -> str:
        return f"The printer returned an unexpected response: {repr(self.response)}"


class FileNotSelected(UnexpectedPrinterResponse):
    """The printer did not confirm selecting a file.

    Raised instead of the plain UnexpectedPrinterResponse so that callers can
    tell a print that cannot have started (the file was never selected) from
    one whose start command was sent.
    """


class CommandNotSent(UnexpectedPrinterResponse):
    """The line failed before any of a command was written to it.

    Raised instead of the plain UnexpectedPrinterResponse so that callers
    can tell a command the printer cannot have received from one whose
    answer was lost.
    """


class PrintAlreadyRunning(MarinerException):
    """A print was asked for while the printer reports one under way."""

    def __str__(self) -> str:
        return "The printer is already printing."

    def get_title(self) -> str:
        return "Print In Progress"

    def get_description(self) -> str:
        return (
            "The printer is already printing. Wait for the print to finish "
            "or stop it first."
        )


class PrintJustStarted(PrintAlreadyRunning):
    """A print was asked for a moment after Meepearl started another.

    The printer has yet to report that first print, so there is nothing to
    cancel: the way out is to wait for the printer to report it, or for
    half a minute if it never does.
    """

    def __str__(self) -> str:
        return "A print was started a moment ago."

    def get_title(self) -> str:
        return "Print Just Started"

    def get_description(self) -> str:
        return (
            "A print was started a moment ago and the printer has yet to "
            "report it. Try again in half a minute."
        )


class UpdateUnderWay(PrintAlreadyRunning):
    """A print was asked for while Meepearl is being updated."""

    def __str__(self) -> str:
        return "Meepearl is being updated."

    def get_title(self) -> str:
        return "Update Under Way"

    def get_description(self) -> str:
        return "Meepearl is being updated. Wait until it is over."


class SomethingMoves(PrintAlreadyRunning):
    """A print was asked for while something else moves at the printer."""


class RobotWorks(SomethingMoves):
    """That is a robot, asked for something from here."""

    def __str__(self) -> str:
        return "A robot is at work at the printer."

    def get_title(self) -> str:
        return "Robot at Work"

    def get_description(self) -> str:
        return (
            "A robot is at work at the printer. Wait until it is done, or go "
            "and see it, then say so on the home page."
        )


class PlateMoves(SomethingMoves):
    """A print was asked for while the plate stirs the resin, or drips."""

    def __str__(self) -> str:
        return "The plate is moving."

    def get_title(self) -> str:
        return "Plate Moving"

    def get_description(self) -> str:
        return "The plate is moving. Wait until it is over, or stop it first."


class PrinterBusy(UnexpectedPrinterResponse):
    """The board refused a command because it is still moving.

    After M25 (pause) a ChiTu board sets the paused flag at once, then spends
    25 seconds or more lifting the build plate. An M24 (resume) sent during
    that lift is refused with ``Er N:<n>`` or ``ErrN:<n>``, and accepted once
    the lift is over. Nothing is wrong, so the client should try again.
    """

    def get_title(self) -> str:
        return "Printer Busy"

    def get_description(self) -> str:
        return (
            "The printer is not ready for this command yet. If the print was "
            "just paused, the printer is still lifting the build plate; try "
            "again in a few seconds. "
            f"The printer responded: {repr(self.response)}"
        )

    def get_http_status(self) -> int:
        return 409

    def get_code(self) -> str:
        return "printer_busy"


class PausedCannotStop(UnexpectedPrinterResponse):
    """A paused print was to stop, on a printer that stops none then."""

    def __init__(self) -> None:
        super().__init__("paused")

    def get_title(self) -> str:
        return "Print Paused"

    def get_description(self) -> str:
        return (
            "This printer does not stop a print that is paused. Resume the "
            "print, then stop it; or stop it from the printer's screen."
        )

    def get_http_status(self) -> int:
        return 409

    def get_code(self) -> str:
        return "paused_cannot_stop"


class UnexpectedResponseLineNumber(MarinerException):
    def __init__(self, response: str, expected: str) -> None:
        self.response = response
        self.expected = expected

    def get_title(self) -> str:
        return "Incorrect Response Line Number"

    def get_description(self) -> str:
        return (
            "The printer returned response for command "
            + f"{repr(self.response)} when Meepearl "
            + "expected Line"
            + "Number {self.expected}"
        )
