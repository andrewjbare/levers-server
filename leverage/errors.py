"""Exceptions raised by the Leverage engine."""


class IllegalMoveError(ValueError):
    """Raised when a move breaks the rules of Leverage.

    This covers malformed paths, moving the wrong player's piece, stepping or
    jumping onto an illegal square, and any move attempted after the game has
    ended. The message explains which rule was broken so a UI can show it.
    """
