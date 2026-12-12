import enum


class ConnectionParticipantRole(enum.Enum):
    """
    Describes whether a participant provides or accepts a connection primitive.
    """

    PROVIDER = "provider"
    ACCEPTOR = "acceptor"
