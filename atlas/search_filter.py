"""Session-local scalar search scores and immutable filters for map requests."""
from collections import OrderedDict
from dataclasses import dataclass
import hashlib
import math
import secrets
import threading
from types import MappingProxyType

import numpy as np

from .i18n import tr


def validate_threshold(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not -1 <= value <= 1:
        raise ValueError(tr('Die Mindestähnlichkeit muss zwischen −1 und 1 liegen.'))
    return float(value)


def automatic_threshold(values):
    """Suggest a query-relative cutoff, not a calibrated relevance decision.

    Use a two-class variance split only for strongly separated populations.
    Otherwise select the upper tail relative to the median and robust spread,
    capped below the best score so a narrow distribution cannot lose all hits.
    Work on all scores once in the search worker, not on the top-100 UI list.
    """
    values = np.asarray(values, dtype=np.float64)
    values = np.sort(values[np.isfinite(values)])
    if not len(values):
        return 0.0
    low, best = values[0], values[-1]
    cutoff = best
    if best - low > 1e-12:
        # Centering avoids cancellation for nearly identical nonzero scores.
        centered = values - values.mean()
        left = np.arange(1, len(values))
        sums = np.cumsum(centered)[:-1]
        between = sums * sums * len(values) / (left * (len(values) - left))
        between[values[:-1] == values[1:]] = 0
        split = int(np.argmax(between))
        separation = between[split] / np.dot(centered, centered)
        if separation >= .85:
            cutoff = (values[split] + values[split + 1]) / 2
        else:
            median = float(np.median(values))
            spread = 1.4826 * float(np.median(np.abs(values - median)))
            lift = .75 * (best - median)
            cutoff = median + (min(2.5 * spread, lift) if spread > 1e-12 else lift)
    # The editable control uses four decimals. Round down so the strongest hit
    # is retained even if its unrounded score is just below a display boundary.
    return validate_threshold(max(-1.0, min(1.0, math.floor(cutoff * 10000) / 10000)))


class SearchScores:
    def __init__(self, scores):
        self.token = secrets.token_hex(12)
        self.scores = MappingProxyType(dict(scores))
        self.values = np.fromiter(self.scores.values(), dtype=np.float64, count=len(self.scores))
        self.values.flags.writeable = False
        self.automatic_threshold = automatic_threshold(self.values)


@dataclass(frozen=True)
class SearchFilter:
    scores: SearchScores | None = None
    threshold: float = -1.0

    def __post_init__(self):
        object.__setattr__(self, 'threshold', validate_threshold(self.threshold))

    @property
    def enabled(self):
        return self.scores is not None

    @property
    def request_key(self):
        return self.scores.token + ':' + self.threshold.hex() if self.enabled else None

    @property
    def key(self):
        return hashlib.sha256(self.request_key.encode()).hexdigest()[:24] if self.enabled else 'all'

    @property
    def count(self):
        return int(np.count_nonzero(self.scores.values >= self.threshold)) if self.enabled else 0

    def sql(self, connection):
        if not self.enabled:
            return '', ()
        scores, threshold = self.scores.scores, self.threshold
        # RTree still restricts visible rows first. One constant-time lookup
        # per candidate avoids huge IN lists, SQL parameter limits and writes.
        connection.create_function('atlas_search_match', 1,
            lambda image_id: int(scores.get(image_id, -math.inf) >= threshold), deterministic=True)
        return ' AND atlas_search_match(i.id)', ()


class SearchScoreCache:
    """At most four result sets; no vectors, image pixels or database writes."""
    def __init__(self, capacity=4):
        self.capacity = capacity
        self.items = OrderedDict()
        self.lock = threading.Lock()

    def put(self, scores):
        result = SearchScores(scores)
        with self.lock:
            self.items[result.token] = result
            while len(self.items) > self.capacity:
                self.items.popitem(last=False)
        return result.token

    def filter(self, token, threshold):
        threshold = validate_threshold(threshold)
        with self.lock:
            result = self.items.get(token)
        if result is None:
            raise ValueError(tr('Suchauswertung nicht mehr verfügbar. Bitte erneut suchen.'))
        return SearchFilter(result, threshold)

    def from_query(self, params):
        key = params.get('search', [None])[0]
        if key is None:
            return SearchFilter()
        if not isinstance(key, str) or len(key) > 80:
            raise ValueError(tr('Ungültiger Suchfilter.'))
        try:
            token, threshold = key.split(':')
            value = float.fromhex(threshold)
        except (ValueError, TypeError, OverflowError):
            raise ValueError(tr('Ungültiger Suchfilter.')) from None
        return self.filter(token, value)
