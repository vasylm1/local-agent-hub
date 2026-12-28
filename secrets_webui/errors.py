# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the vault and the skills catalog answer when they refuse. The text is for the person."""


class Refused(Exception):
    code = 400


class NotAllowed(Refused):
    code = 403


class NotFound(Refused):
    code = 404

    def __init__(self, text="not found"):
        super().__init__(text)


class Conflict(Refused):
    code = 409


class TooLarge(Refused):
    code = 413


class Locked(Refused):
    """The vault is encrypted and the password was not entered yet."""

    code = 423

    def __init__(self):
        super().__init__("locked; enter the master password in the browser")
