import threading
from time import monotonic


DEFAULT_COOLDOWN_SECONDS = 5

_last_saved = {}
_lock = threading.Lock()


def should_save_detection(
    species: str,
    cooldown_seconds: int = DEFAULT_COOLDOWN_SECONDS,
) -> bool:
    """
    Allow a detection to be saved only if its species cooldown has expired.
    Shared by the webcam endpoint and background detection worker.
    """

    species_key = species.strip().lower()
    current_time = monotonic()

    with _lock:
        last_saved = _last_saved.get(species_key)

        if (
            last_saved is not None
            and current_time - last_saved < cooldown_seconds
        ):
            return False

        _last_saved[species_key] = current_time
        return True
