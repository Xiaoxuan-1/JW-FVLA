from __future__ import annotations

from typing import List, Tuple

import imageio.v2 as imageio
import numpy as np
from scipy import ndimage
from scipy.signal import convolve2d
from skimage import measure


def flux_values(magnetogram: np.ndarray) -> Tuple[float, float, float, float]:
    pos_sum = float(np.sum(magnetogram[magnetogram > 0]))
    neg_sum = float(np.sum(magnetogram[magnetogram < 0]))
    sign_sum = pos_sum + neg_sum
    unsign_sum = pos_sum - neg_sum
    return pos_sum, neg_sum, sign_sum, unsign_sum


def gradient(image: np.ndarray) -> np.ndarray:
    sobelx = [[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]
    sobely = [[1, 2, 1], [0, 0, 0], [-1, -2, -1]]
    gx = convolve2d(image, sobelx, mode="same")
    gy = convolve2d(image, sobely, mode="same")
    return np.sqrt(gx**2 + gy**2)


def gradient_mean(image: np.ndarray) -> float:
    return float(np.mean(gradient(image).flatten()))


def extract_nl(image: np.ndarray):
    avg10 = (1.0 / 100.0) * np.ones([10, 10])
    avgim = convolve2d(image, avg10, mode="same")
    return measure.find_contours(avgim, level=0)


def nl_mask_gen(contours, image: np.ndarray) -> np.ndarray:
    mask = np.zeros(image.shape)
    for contour in contours:
        for i in range(len(contour)):
            y = int(round(float(contour[i, 1])))
            x = int(round(float(contour[i, 0])))
            if 0 <= x < mask.shape[0] and 0 <= y < mask.shape[1]:
                mask[x, y] = 1.0
    return mask


def find_tgwnl(image: np.ndarray) -> np.ndarray:
    m = 0.2 * float(np.max(np.abs(image)))
    out = np.zeros((image.shape[1], image.shape[0]))
    out[np.abs(image) >= m] = 1
    return out


def nl_features(image: np.ndarray) -> Tuple[float, float]:
    grad = gradient(image)
    contours = extract_nl(image)
    if not contours:
        return 0.0, 0.0
    ma = nl_mask_gen(contours, image)
    gwnl = grad * ma
    thresh = find_tgwnl(gwnl)
    _lines, numlines = ndimage.label(thresh, np.ones((3, 3)))
    return float(np.sum(thresh)), float(numlines)


def png_to_magnetogram_minus_offset(png_path: str) -> np.ndarray:
    arr = imageio.imread(png_path).astype(float)
    if arr.ndim == 3 and arr.shape[2] >= 3:
        w = np.array([0.299, 0.587, 0.114])
        gray = np.sum(arr[:, :, :3] * w, axis=2)
    elif arr.ndim == 2:
        gray = arr
    else:
        raise ValueError(f"Unexpected image shape: {arr.shape}")
    return gray - 128.0


def format_spaced_number(x: float) -> str:
    return f"{float(x):.3f}"


def compute_sequence_physics(png_paths: List[str]) -> List[Tuple[float, float, float, float]]:
    frames: List[Tuple[float, float, float, float]] = []
    for p in png_paths:
        img = png_to_magnetogram_minus_offset(p)
        gm = gradient_mean(img)
        nl, nlf = nl_features(img)
        _pos, _neg, _sign, unsign = flux_values(img)
        frames.append((gm, float(unsign), nl, nlf))
    return frames


def build_physics_query(frames: List[Tuple[float, float, float, float]]) -> str:
    prefix = (
        "Given a set of 30 magnetograms of the same solar active region in time order, "
        "please analyze the sequence step by step and, based on how the full sequence "
        "evolves over time, determine whether a flare eruption is occurring. "
        "Step 1: Analyze key features of each magnetogram. "
        "Step 2: Compare the sequence for dynamic changes using the given physical "
        "parameters (gradient mean, total unsigned flux, NL length, NL fragment count) "
        "and their relation to flare activity. "
        "Step 3: Relate changes to typical flare evolution. "
        "Step 4: Summarize your conclusions and give exactly one binary label: "
        "1 if a flare eruption is occurring, 0 if there is no flare eruption. "
    )
    parts: List[str] = []
    for gm, tuf, nll, nlf in frames:
        parts.append(
            "<image>The physical parameters: "
            f"Gradient mean: {format_spaced_number(gm)}, "
            f"Total unsigned flux: {format_spaced_number(tuf)} Wb, "
            f"NL length: {format_spaced_number(nll)} pixel, "
            f"NL no. fragments: {format_spaced_number(nlf)}"
        )
    suffix = " Return exactly one character: '1' or '0' only. "
    return prefix + "".join(parts) + suffix
