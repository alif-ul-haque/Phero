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
    ScaleReading,
)


class NotReadyError(RuntimeError):
    """This part of the agent is not built yet."""


class DetectorNotReady:
    async def detect(self, image: ImageRef) -> DetectionResult:
        raise NotReadyError("The detector is not installed (ML-03)")


class BrandRecognizerNotReady:
    async def recognize(self, image: ImageRef, items: Sequence[Detection]) -> BrandResult:
        raise NotReadyError("The brand reader is not installed (ML-05)")


class ScaleReaderNotReady:
    async def read(self, image: ImageRef) -> ScaleReading:
        raise NotReadyError("The scale reader is not installed (ML-07)")
