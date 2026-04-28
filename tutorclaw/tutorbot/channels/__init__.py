"""Chat channels module with plugin architecture."""

from tutorclaw.tutorbot.channels.base import BaseChannel
from tutorclaw.tutorbot.channels.manager import ChannelManager

__all__ = ["BaseChannel", "ChannelManager"]
