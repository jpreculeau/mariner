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


class UnexpectedPrinterResponse(MarinerException):
    def __init__(self, response: str) -> None:
        self.response = response

    def get_title(self) -> str:
        return "Unexpected Printer Response"

    def get_description(self) -> str:
        return f"The printer returned an unexpected response: {repr(self.response)}"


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


class UnexpectedResponseLineNumber(MarinerException):
    def __init__(self, response: str, expected: str) -> None:
        self.response = response
        self.expected = expected

    def get_title(self) -> str:
        return "Incorrect Response Line Number"

    def get_description(self) -> str:
        return (
            "The printer returned response for command "
            + f"{repr(self.response)} when Mariner3D "
            + "expected Line"
            + "Number {self.expected}"
        )
