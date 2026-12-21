"""Exceptions raised by sabiana-modbus."""

from __future__ import annotations


class SabianaError(Exception):
    """Base class for errors raised by this library."""


class UnsupportedBoardError(SabianaError):
    """The unit answered, but it is not a Sabiana fan coil board."""


class OutOfRangeError(SabianaError, ValueError):
    """A value lies outside the range the board accepts for it."""
