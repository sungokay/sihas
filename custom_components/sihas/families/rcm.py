"""RCM: accepted type identifier without evidenced semantics."""
from __future__ import annotations

from .registration import FamilyRegistration

# No decoder, commands, presentation or runtime; manual setup takes entered facts.
FAMILY = FamilyRegistration(identified_by_address=False)
