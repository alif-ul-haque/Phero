"""Stand-ins until the trained models exist.

They raise instead of inventing a result. The agent treats that as a failed check and holds the
drop-off for a person, so nothing is paid on made-up data.
"""

from __future__ import annotations

from collections.abc import Sequence

from phero.application.ports.ml import (
    BrandResult,
    Detection,
    DetectionResult,
    ImageRef,
)


class NotReadyError(RuntimeError):
    """This part of the agent is not built yet."""


class DetectorNotReady:
    async def detect(self, image: ImageRef) -> DetectionResult:
        raise NotReadyError("The detector is not trained yet (ML-03)")


class BrandRecognizerNotReady:
    async def recognize(self, image: ImageRef, items: Sequence[Detection]) -> BrandResult:
        raise NotReadyError("The brand model is not trained yet (ML-04)")
