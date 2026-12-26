"""source_extract.diagrams.markers.open_ray_check — Keep an open centre inside its outline."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS


class OpenRayCheck:
    """Accept an open-marker centre whose rays hit the outline."""

    def accepts(self, cleaned: np.ndarray, x_page: float, y_page: float) -> bool:
        return self.miss_count(cleaned, x_page, y_page) <= int(
            MARKER_READ_LIMITS["open_ray_miss_max"]
        )

    def miss_count(self, cleaned: np.ndarray, x_page: float, y_page: float) -> int:
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        step = int(MARKER_READ_LIMITS["open_ray_step_deg"])
        low = int(MARKER_READ_LIMITS["open_ray_min_px"])
        high = int(MARKER_READ_LIMITS["open_ray_max_px"])
        xi = int(round(x_page))
        yi = int(round(y_page))
        miss = 0
        for angle in range(0, 360, step):
            rad = np.deg2rad(angle)
            hit = False
            for dist in range(low, high + 1):
                xx = int(round(xi + dist * np.cos(rad)))
                yy = int(round(yi + dist * np.sin(rad)))
                if (
                    0 <= yy < cleaned.shape[0]
                    and 0 <= xx < cleaned.shape[1]
                    and int(cleaned[yy, xx]) < ink
                ):
                    hit = True
                    break
            miss += int(not hit)
        return miss
