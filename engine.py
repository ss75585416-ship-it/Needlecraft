"""Needlecraft, local image to DST. Dimensions in mm, internal DST units of 0.1 mm."""

import io, math, base64, time
import cv2, numpy as np, pyembroidery as pe
from PIL import Image, ImageOps
from collections import Counter
from skimage.morphology import skeletonize
import kernel

cv2.setNumThreads(1)


def write_dst(records):
    p = pe.EmbPattern()
    p.metadata("name", "NEEDLECRAFT")
    x = y = 0
    for k, dx, dy in records:
        x += dx
        y += dy
        p.add_stitch_absolute(
            {"s": pe.STITCH, "c": pe.COLOR_CHANGE, "j": pe.JUMP}[k], x, -y
        )
    p.end()
    f = io.BytesIO()
    pe.write_dst(p, f, {"encode": False})
    raw = f.getvalue()
    points = np.vstack(([0, 0], np.cumsum([(x, y) for _, x, y in records], axis=0)))
    lo = points.min(0)
    hi = points.max(0)
    header = raw[:512]
    for tag, value, width in [
        (b"ST", len(records), 7),
        (b"+X", hi[0], 5),
        (b"-X", -lo[0], 5),
        (b"+Y", hi[1], 5),
        (b"-Y", -lo[1], 5),
    ]:
        j = header.index(tag + b":") + len(tag) + 1
        header = (
            header[:j] + str(int(value)).rjust(width).encode() + header[j + width :]
        )
    return header + raw[512:]


def decode_dst(data):
    if len(data) < 515 or (len(data) - 512) % 3:
        raise ValueError("Invalid length")
    out = []
    for i in range(512, len(data), 3):
        a, b, c = data[i : i + 3]
        if (a, b, c) == (0, 0, 243):
            if i != len(data) - 3:
                raise ValueError("Trailing records")
            return out
        if c & 3 != 3:
            raise ValueError("Invalid control bits")
        x = (
            ((a & 1) > 0)
            - ((a & 2) > 0)
            + 3 * (((b & 1) > 0) - ((b & 2) > 0))
            + 9 * (((a & 4) > 0) - ((a & 8) > 0))
            + 27 * (((b & 4) > 0) - ((b & 8) > 0))
            + 81 * (((c & 4) > 0) - ((c & 8) > 0))
        )
        y = (
            ((a & 128) > 0)
            - ((a & 64) > 0)
            + 3 * (((b & 128) > 0) - ((b & 64) > 0))
            + 9 * (((a & 32) > 0) - ((a & 16) > 0))
            + 27 * (((b & 32) > 0) - ((b & 16) > 0))
            + 81 * (((c & 32) > 0) - ((c & 16) > 0))
        )
        out.append(("c" if c & 0xC0 == 0xC0 else "j" if c & 128 else "s", x, y))
    raise ValueError("Missing END")


def png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode()


def load_image(data, background, tolerance):
    im = Image.open(io.BytesIO(data))
    if (
        im.format not in ("PNG", "JPEG", "WEBP", "BMP")
        or im.width * im.height > 25000000
    ):
        raise ValueError("Choose a PNG, JPG, WebP or BMP under 25 megapixels.")
    im = ImageOps.exif_transpose(im)
    im.thumbnail((1800, 1800))
    a = np.array(im.convert("RGBA"))
    rgb = a[:, :, :3]
    alpha = a[:, :, 3]
    if background == "alpha" or (background == "auto" and np.any(alpha < 100)):
        fg = alpha > 100
    else:
        border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
        bg = (
            np.median(border, axis=0)
            if background == "auto"
            else np.array([255] * 3 if background == "white" else [0] * 3)
        )
        # Remove near-background colours everywhere, including enclosed openings.
        fg = np.linalg.norm(rgb.astype(float) - bg, axis=2) > tolerance
        fg &= alpha > 100
    n, lab, st, _ = cv2.connectedComponentsWithStats(fg.astype("uint8"), 8)
    keep = st[:, 4] >= 4
    keep[0] = False
    fg = keep[lab]
    yy, xx = np.where(fg)
    if not len(xx):
        raise ValueError("No foreground detected. Change background mode/tolerance.")
    sl = np.s_[yy.min() : yy.max() + 1, xx.min() : xx.max() + 1]
    return rgb[sl].copy(), fg[sl].copy()


def segment(rgb, fg, k, cleanup):
    # Lab clustering reduces sensitivity to lighting; connected regions retained separately.
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    vals = lab[fg].astype("float32")
    cv2.setRNGSeed(19)
    sample = vals[:: max(1, len(vals) // 30000)]
    k = min(k, len(np.unique(sample, axis=0)))
    _, _, cent = cv2.kmeans(
        sample,
        k,
        None,
        (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 35, 0.2),
        2,
        cv2.KMEANS_PP_CENTERS,
    )
    ids = np.empty(len(vals), np.int16)
    for i in range(0, len(vals), 40000):
        ids[i : i + 40000] = np.argmin(
            ((vals[i : i + 40000, None, :] - cent[None, :, :]) ** 2).sum(2), axis=1
        )
    labels = np.full(fg.shape, -1, np.int16)
    labels[fg] = ids
    if cleanup:
        best = np.zeros(fg.shape, np.uint8)
        new = labels.copy()
        for ci in range(k):
            votes = cv2.boxFilter(
                (labels == ci).astype("uint8"), -1, (5, 5), normalize=False
            )
            new[(votes > best) & fg] = ci
            best = np.maximum(best, votes)
        labels = new
    palette = []
    objects = []
    for c in range(k):
        m = labels == c
        palette.append(
            tuple(int(v) for v in np.median(rgb[m], axis=0)) if m.any() else (0, 0, 0)
        )
        n, cc, st, _ = cv2.connectedComponentsWithStats(m.astype("uint8"), 8)
        for j in range(1, n):
            x, y, w, h, area = map(int, st[j])
            if area < (12 if cleanup else 4):
                continue
            if len(objects) >= 900:
                raise ValueError(
                    "Over 900 regions. Reduce colours or simplify artwork."
                )
            patch = cc[y : y + h, x : x + w] == j
            objects.append(
                dict(
                    id=len(objects) + 1,
                    color=c,
                    x=x,
                    y=y,
                    w=w,
                    h=h,
                    area=area,
                    mask=patch,
                )
            )
    if len(objects) > 3000:
        raise ValueError(
            "Too many fragments. Reduce thread colors or simplify the artwork."
        )
    return palette, objects


def chains_of(mask):
    """Skeleton graph, splitting at junctions. Suppress redundant diagonals at corners."""
    sk = skeletonize(mask)
    ys, xs = np.where(sk)
    nodes = set(zip(xs.tolist(), ys.tolist()))
    adj = {}
    for x, y in nodes:
        adj[x, y] = sorted(
            (x + dx, y + dy)
            for dx, dy in [
                (1, 0),
                (-1, 0),
                (0, 1),
                (0, -1),
                (1, 1),
                (1, -1),
                (-1, 1),
                (-1, -1),
            ]
            if (x + dx, y + dy) in nodes
            and not (dx and dy and ((x + dx, y) in nodes or (x, y + dy) in nodes))
        )
    seen = set()
    chains = []

    def walk(a, b):
        path = [a, b]
        seen.add(tuple(sorted((a, b))))
        while len(adj[b]) == 2:
            c = next(z for z in adj[b] if z != a)
            edge = tuple(sorted((b, c)))
            if edge in seen:
                break
            seen.add(edge)
            path.append(c)
            a, b = b, c
        return np.asarray(path, float)

    for a in sorted(nodes, key=lambda a: (len(adj[a]) == 2, a)):
        for b in adj[a]:
            if tuple(sorted((a, b))) not in seen:
                chains.append(walk(a, b))
    return chains


def lobes(objects, scale):
    from skimage.segmentation import watershed
    from skimage.feature import peak_local_max

    result = []
    for o in objects:
        m = o["mask"]
        d = cv2.distanceTransform(np.pad(m.astype("uint8"), 1), cv2.DIST_L2, 5)[
            1:-1, 1:-1
        ]
        radius = d.max()
        if radius < scale * 1.1 or o["area"] < 6 * radius**2:
            result.append(o)
            continue
        d = cv2.GaussianBlur(d, (0, 0), max(0.7, float(radius) * 0.15))
        peaks = peak_local_max(
            d,
            min_distance=max(2, int(radius * 1.05)),
            threshold_rel=0.73,
            exclude_border=False,
            num_peaks=17,
        )
        if not 3 <= len(peaks) <= 16:
            result.append(o)
            continue
        marks = np.zeros(m.shape, np.int32)
        for j, (y, x) in enumerate(peaks, 1):
            marks[y, x] = j
        parts = watershed(-d, marks, mask=m)
        for j in range(1, len(peaks) + 1):
            b = parts == j
            y, x = np.where(b)
            l, t = x.min(), y.min()
            r, u = x.max() + 1, y.max() + 1
            result.append(
                dict(
                    color=o["color"],
                    mask=b[t:u, l:r].copy(),
                    area=len(x),
                    x=int(o["x"] + l),
                    y=int(o["y"] + t),
                    w=int(r - l),
                    h=int(u - t),
                )
            )
    if len(result) > 900:
        raise ValueError("Too many petal regions.")
    for i, o in enumerate(result, 1):
        o["id"] = i
    return result


def generate(data, opts):
    start = time.perf_counter()
    wmm = float(opts.get("width", 100))
    hmm = float(opts.get("height", 100))
    pitch = float(opts.get("density", 0.36))
    k = int(opts.get("colors", 3))
    tol = float(opts.get("tolerance", 45))
    hw = float(opts.get("hoop_width", 127))
    hh = float(opts.get("hoop_height", 127))
    margin = float(opts.get("margin", 5))
    if not (
        5 <= wmm <= 400
        and 5 <= hmm <= 400
        and 0.3 <= pitch <= 0.8
        and 1 <= k <= 12
        and 5 <= tol <= 200
        and 10 <= hw <= 600
        and 10 <= hh <= 600
        and 0 <= margin <= 25
    ):
        raise ValueError(
            "Check dimensions (5 to 400 mm), hoop, colour count and pitch."
        )
    if (
        opts.get("fit", "contain") not in ("contain", "exact")
        or opts.get("background", "auto") not in ("auto", "alpha", "white", "black")
        or opts.get("motion", "auto") not in ("auto", "satin", "fill", "run")
    ):
        raise ValueError("Unsupported mode")
    rgb0, fg0 = load_image(data, opts.get("background", "auto"), tol)
    H, W = fg0.shape
    if opts.get("fit", "contain") == "contain":
        s = min(wmm / max(W - 1, 1), hmm / max(H - 1, 1))
        wmm = s * max(W - 1, 1)
        hmm = s * max(H - 1, 1)
    if min(wmm, hmm) < 0.1:
        raise ValueError(
            "Artwork has no two-dimensional extent; expand the source line."
        )
    scale = min(10, 2000 / max(wmm, hmm))
    PW = max(3, round(wmm * scale) + 1)
    PH = max(3, round(hmm * scale) + 1)
    sx = (PW - 1) / wmm
    sy = (PH - 1) / hmm
    fg = cv2.resize(fg0.astype("uint8"), (PW, PH), interpolation=cv2.INTER_NEAREST) > 0
    rgb = cv2.resize(rgb0, (PW, PH), interpolation=cv2.INTER_NEAREST)

    if wmm > hw - 2 * margin + 1e-6 or hmm > hh - 2 * margin + 1e-6:
        raise ValueError(
            f"Artwork needs {wmm:.1f} × {hmm:.1f} mm. Reduce the size or change the hoop and margin."
        )
    palette, objects = segment(rgb, fg, k, opts.get("cleanup", True))
    if opts.get("petals"):
        objects = lobes(objects, scale)
    if not objects:
        raise ValueError("No regions at chosen scale.")
    for o in objects:
        o["allowed"] = cv2.dilate(
            np.pad(o["mask"].astype("uint8"), 1), np.ones((3, 3), np.uint8)
        )

    def limits(size, field):
        total = int(math.floor(size * 10 + 1e-6))
        radius = math.floor((field - 2 * margin) * 5 + 1e-6)
        return -min(radius, total // 2), min(radius, total - total // 2)

    xmin, xmax = limits(wmm, hw)
    ymin, ymax = limits(hmm, hh)

    def toq(p):
        return (
            max(xmin, min(xmax, round((p[0] - (PW - 1) / 2) / sx * 10))),
            max(ymin, min(ymax, round(((PH - 1) / 2 - p[1]) / sy * 10))),
        )

    def pix(p):
        return (p[0] * sx / 10 + (PW - 1) / 2, (PH - 1) / 2 - p[1] * sy / 10)

    def safe(a, b, o):
        ax, ay = pix(a)
        bx, by = pix(b)
        return bool(
            kernel.lib.within(
                o["allowed"].ctypes.data,
                o["w"] + 2,
                o["h"] + 2,
                ax - o["x"] + 1,
                ay - o["y"] + 1,
                bx - o["x"] + 1,
                by - o["y"] + 1,
            )
        )

    def simplify(path, o, maxlen=3.0):
        """Remove near-duplicate penetrations only if the replacement chord stays inside."""
        if len(path) < 2:
            return []
        clean = [path[0]]
        for p in path[1:]:
            if p != clean[-1]:
                clean.append(p)
        if len(clean) < 2:
            return []
        # Preserve endpoints; remove a short internal step if skipping is safe.
        out = [clean[0]]
        for i in range(1, len(clean) - 1):
            p = clean[i]
            q = clean[i + 1]
            if (
                math.dist(out[-1], p) < 3
                and math.dist(out[-1], q) <= maxlen * 10
                and safe(out[-1], q, o)
            ):
                continue
            if q == out[-1] and math.dist(p, q) < 5:
                continue
            out.append(p)
        if clean[-1] != out[-1]:
            if (
                len(out) > 1
                and math.dist(out[-1], clean[-1]) < 3
                and 3 <= math.dist(out[-2], clean[-1]) <= maxlen * 10
                and safe(out[-2], clean[-1], o)
            ):
                out[-1] = clean[-1]
            else:
                out.append(clean[-1])
        # Rounding at a tight turn can leave a tiny step. Prefer a small
        # in-mask adjustment to cutting a chord across negative space.
        for i in range(1, len(out)):
            if math.dist(out[i - 1], out[i]) >= 3:
                continue
            candidates = []
            for j in (i - 1, i):
                x, y = out[j]
                neighbors = out[max(0, j - 1) : j] + out[j + 1 : j + 2]
                for dx in range(-2, 3):
                    for dy in range(-2, 3):
                        cost = dx * dx + dy * dy
                        if not 1 <= cost <= 4:
                            continue
                        t = (x + dx, y + dy)
                        if not (xmin <= t[0] <= xmax and ymin <= t[1] <= ymax):
                            continue
                        if all(
                            3 <= math.dist(t, u) <= maxlen * 10 and safe(t, u, o)
                            for u in neighbors
                        ):
                            candidates.append((cost, j, t))
            if candidates:
                _, j, t = min(candidates)
                out[j] = t
        return (
            out if len(out) > 1 and max(math.dist(out[0], q) for q in out) >= 3 else []
        )

    def project(p, o):
        return toq((p[0] + o["x"], p[1] + o["y"]))

    def skeleton_paths(o, curved=False):
        m = o["mask"]
        chains = chains_of(m)
        result = []
        for chain in chains:
            if len(chain) < 2:
                continue
            dist = np.r_[0, np.cumsum(np.linalg.norm(np.diff(chain, axis=0), axis=1))]
            L = dist[-1]
            if L < 0.3 * scale:
                continue
            if not curved:
                # RDP on the skeleton followed by chord validation; split long strokes.
                v = cv2.approxPolyDP(
                    chain.astype("float32").reshape(-1, 1, 2),
                    max(0.35, 0.10 * scale),
                    False,
                ).reshape(-1, 2)
                path = [project(v[0], o)]
                for a, b in zip(v[:-1], v[1:]):
                    n = max(1, math.ceil(np.linalg.norm(b - a) / (2 * scale)))
                    path.extend(project(p, o) for p in np.linspace(a, b, n + 1)[1:])
                # Split unsafe chords, revert to raw skeleton where approximation cuts corners.
                if any(not safe(a, b, o) for a, b in zip(path, path[1:])):
                    path = [project(p, o) for p in chain]
                path = simplify(path, o, 2.5)
                if path:
                    result.append(path)
            else:
                # Arc-length sampled tangent and opposing boundary rays, with independent local spans.
                n = max(2, math.ceil(L / (pitch * 0.5 * scale)))
                samples = np.linspace(0, L, n + 1)
                path = []
                for j, t in enumerate(samples):
                    interp = lambda u: np.array(
                        [
                            np.interp(u, dist, chain[:, 0]),
                            np.interp(u, dist, chain[:, 1]),
                        ]
                    )
                    p = interp(t)
                    v = interp(min(L, t + scale * 0.6)) - interp(
                        max(0, t - scale * 0.6)
                    )
                    norm = np.linalg.norm(v)
                    if norm < 1e-6:
                        continue
                    normal = np.array([-v[1], v[0]]) / norm
                    rails = []
                    for sign in [-1, 1]:
                        last = p
                        for length in np.arange(0.5, 3.25 * scale + 0.5, 0.5):
                            q = p + sign * normal * length
                            x, y = np.rint(q).astype(int)
                            if not (
                                0 <= x < m.shape[1] and 0 <= y < m.shape[0] and m[y, x]
                            ):
                                break
                            last = q
                        rails.append(project(last, o))
                    if math.dist(*rails) < 3 or not safe(*rails, o):
                        continue
                    if j % 2:
                        rails.reverse()
                    if path and (
                        math.dist(path[-1], rails[0]) > 64
                        or not safe(path[-1], rails[0], o)
                    ):
                        if len(path) > 1:
                            result.append(simplify(path, o, 6.5))
                        path = []
                    path.append(rails[0])
                if len(path) > 1:
                    result.append(simplify(path, o, 6.5))
        return [p for p in result if len(p) > 1]

    def rows(o, angle, gap, satin=False):
        m = o["mask"]
        h, w = m.shape
        size = int(math.ceil(math.hypot(h, w))) + 6
        M = cv2.getRotationMatrix2D(((w - 1) / 2, (h - 1) / 2), float(angle), 1)
        M[:, 2] += np.array([(size - w) / 2, (size - h) / 2])
        inv = cv2.invertAffineTransform(M)
        rot = cv2.warpAffine(
            m.astype("uint8"), M, (size, size), flags=cv2.INTER_NEAREST
        )

        def point(x, y):
            return project(
                (
                    inv[0, 0] * x + inv[0, 1] * y + inv[0, 2],
                    inv[1, 0] * x + inv[1, 1] * y + inv[1, 2],
                ),
                o,
            )

        spans = kernel.spans(rot, gap * scale * (0.5 if satin else 1))
        if satin and any((b - a) / scale > 6.2 for _, _, a, b in spans):
            return rows(o, angle, gap, False)
        paths = []
        active = []
        current = []
        prev = -1
        for j, y, a, b in spans:
            if j != prev:
                active = current if j == prev + 1 else []
                current = []
                prev = j
            A = point(a, y)
            B = point(b, y)
            if math.dist(A, B) < 3:
                continue
            matches = []
            for idx in active:
                end = paths[idx][-1]
                d0 = math.dist(end, A)
                d1 = math.dist(end, B)
                rev = d1 < d0
                if min(d0, d1) > max(21, 35 * gap):
                    continue
                dest = (A if rev else B) if satin else (B if rev else A)
                if safe(end, dest, o):
                    matches.append((min(d0, d1), idx, rev))
            if matches:
                _, idx, rev = min(matches)
                active.remove(idx)
                path = paths[idx]
            else:
                idx = len(paths)
                rev = False
                path = []
                paths.append(path)
            if rev:
                a, b, A, B = b, a, B, A
            if satin:
                if not path:
                    path.append(A)
                path.append(B)
            else:
                path.append(A)
                for x in kernel.row(
                    a, b, min(3.0, gap * 7.5) * scale, [0, 0.33, 0.66][j % 3]
                ):
                    path.append(point(x, y))
            current.append(idx)
        return [q for p in paths if (q := simplify(p, o, 6.4 if satin else 4.2))], (
            "satin" if satin else "fill"
        )

    mode = opts.get("motion", "auto")
    for o in objects:
        m = o["mask"]
        dist = cv2.distanceTransform(np.pad(m.astype("uint8"), 1), cv2.DIST_L2, 5)[
            1:-1, 1:-1
        ]
        o["width"] = float(2 * dist.max() / scale)
        moments = cv2.moments(m.astype("uint8"))
        o["angle"] = 90 + math.degrees(
            0.5 * math.atan2(2 * moments["mu11"], moments["mu20"] - moments["mu02"])
        )
        o["cache"] = {}

    def plan(o, v):
        width = o["width"]
        a = o["angle"]
        cache = o["cache"]

        def skeleton(curve):
            if curve not in cache:
                cache[curve] = skeleton_paths(o, curve)
            return cache[curve]

        if mode == "run" or (mode == "auto" and width < 0.95):
            p = skeleton(False)
            if p or mode == "run":
                return p, "run", None
        if (
            mode in ("satin", "auto")
            and width <= 6.2
            and v == 1
            and max(o["w"], o["h"]) > 2.8 * scale
        ):
            p = skeleton(True)
            if p:
                return p, "turning satin", None
        angle = [a, a + 45, 0][v]
        p, kind = rows(o, angle, pitch, mode in ("auto", "satin") and width <= 6.2)
        if not p:
            return skeleton(False), "run", None
        return p, kind, round(angle % 180, 1)

    def build(v):
        rec = []
        pos = (0, 0)
        order = []
        details = []
        counts = Counter()
        excluded = []
        sewn_edges = set()

        def move(q, role):
            nonlocal pos
            dx = q[0] - pos[0]
            dy = q[1] - pos[1]
            if not dx and not dy:
                return
            jump = role == "jump"
            n = max(
                1,
                math.ceil(max(abs(dx), abs(dy)) / 121)
                if jump
                else math.ceil(math.hypot(dx, dy) / 64),
            )
            old = pos
            for j in range(1, n + 1):
                dest = (old[0] + round(dx * j / n), old[1] + round(dy * j / n))
                rec.append(("j" if jump else "s", dest[0] - pos[0], dest[1] - pos[1]))
                if not jump:
                    counts[role] += 1
                    sewn_edges.add((len(order), tuple(sorted((pos, dest)))))
                pos = dest
                if len(rec) > 200000:
                    raise ValueError(
                        "Over 200,000 commands. Reduce dimensions or detail."
                    )

        for c in sorted(
            range(len(palette)),
            key=lambda c: -sum(o["area"] for o in objects if o["color"] == c),
        ):
            group = []
            for o in objects:
                if o["color"] != c:
                    continue
                paths, kind, angle = plan(o, v)
                if paths:
                    group.append((o, paths, kind, angle))
                else:
                    excluded.append(o["id"])
            if not group:
                continue
            if order:
                rec.append(("c", 0, 0))
            order.append(c)
            while group:
                idx = min(
                    range(len(group)),
                    key=lambda i: min(
                        math.dist(pos, group[i][1][0][0]),
                        math.dist(pos, group[i][1][-1][-1]),
                    ),
                )
                o, paths, kind, angle = group.pop(idx)
                begin = len(rec)
                first = True
                stages = []
                if opts.get("underlay") and kind == "fill" and o["width"] >= 7:
                    if "under" not in o["cache"]:
                        inset = cv2.erode(
                            np.pad(o["mask"].astype("uint8"), 1),
                            np.ones((3, 3), np.uint8),
                            iterations=max(1, round(scale * 0.7)),
                        )[1:-1, 1:-1]
                        o["cache"]["under"] = rows(
                            dict(o, mask=inset), o["angle"] + 90, 2.4
                        )[0]
                    stages.append(("underlay", o["cache"]["under"]))
                stages.append((kind, paths))
                for role, stage in stages:
                    for path in kernel.route(stage, pos):

                        def covered(a, b):
                            return (len(order), tuple(sorted((a, b)))) in sewn_edges

                        if role != "underlay":
                            while len(path) > 1 and covered(path[0], path[1]):
                                path = path[1:]
                            while len(path) > 1 and covered(path[-2], path[-1]):
                                path = path[:-1]
                            if len(path) < 2:
                                continue
                        if pos != path[0]:
                            use_run = (
                                not first
                                and not covered(pos, path[0])
                                and 3 <= math.dist(pos, path[0]) <= 24
                                and safe(pos, path[0], o)
                            )
                            move(path[0], "travel run" if use_run else "jump")
                        first = False
                        for q in path[1:]:
                            move(q, "jump" if covered(pos, q) else role)
                details.append(
                    {
                        "id": o["id"],
                        "thread": len(order),
                        "type": kind,
                        "angle_deg": angle,
                        "sewn": sum(r[0] == "s" for r in rec[begin:]),
                    }
                )
        if not any(r[0] == "s" for r in rec):
            raise ValueError(
                "No sewable paths. Increase the size or use automatic mode."
            )
        raw = write_dst(rec)
        dec = decode_dst(raw)
        fields = dict(
            line.split(b":", 1) for line in raw[:512].split(b"\r") if b":" in line
        )
        if int(fields[b"ST"]) != len(dec) or int(fields[b"CO"]) != len(order) - 1:
            raise ValueError("Incorrect record counts in DST header.")
        if dec != rec:
            raise ValueError("DST readback mismatch.")
        ss = 3 if max(PH, PW) < 1100 else 2
        mask = np.zeros((PH * ss, PW * ss), np.uint8)
        cur = (0, 0)
        ci = 0
        lens = []
        jumps = []
        sewn_pts = []
        duplicates = Counter()
        sequence = []
        colorcounts = Counter()
        lengths = Counter()
        hits = Counter()
        model = 0.32
        for kind, dx, dy in dec:
            dest = (cur[0] + dx, cur[1] + dy)
            if (
                abs(dest[0]) / 5 > hw - 2 * margin + 1e-6
                or abs(dest[1]) / 5 > hh - 2 * margin + 1e-6
            ):
                raise ValueError("Rounded movement outside hoop margin.")
            if kind == "c":
                ci += 1
            elif kind == "j":
                jumps.append(math.hypot(dx, dy) / 10)
            else:
                a = tuple(round((v + 0.5) * ss - 0.5) for v in pix(cur))
                b = tuple(round((v + 0.5) * ss - 0.5) for v in pix(dest))
                cv2.line(mask, a, b, 1, 1)
                length = math.hypot(dx, dy) / 10
                lens.append(length)
                lengths[ci] += length
                sewn_pts.extend([cur, dest])
                duplicates[(ci, tuple(sorted((cur, dest))))] += 1
                colorcounts[ci] += 1
                hits[dest] += 1
            sequence.append([kind, dest[0] / 10, -dest[1] / 10, ci])
            cur = dest
        allpoints = np.vstack(([0, 0], np.cumsum([(x, y) for _, x, y in dec], axis=0)))
        for sign in (1, -1):
            for axis, letter in enumerate("XY"):
                key = (("+" if sign > 0 else "-") + letter).encode()
                if int(fields[key]) != max(sign * allpoints[:, axis]):
                    raise ValueError("DST header extent check failed.")
        dims = np.ptp(sewn_pts, axis=0) / 10
        if max(lens) > 6.6 or min(lens) <= 0:
            raise ValueError("Invalid stitch length")
        distance = cv2.distanceTransform(1 - mask, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        footprint = np.clip(0.5 + model * scale * ss / 2 - distance, 0, 1)
        ref = cv2.resize(
            fg.astype("uint8"), (PW * ss, PH * ss), interpolation=cv2.INTER_NEAREST
        )
        inter = float((ref * footprint).sum())
        union = float(ref.sum()) + float(footprint.sum()) - inter
        coverage = 100 * inter / max(1, int(ref.sum()))
        spill = 100 * (float(footprint.sum()) - inter) / max(1, float(footprint.sum()))
        iou = 100 * inter / max(1, union)
        short = sum(v < 0.3 for v in lens)
        rep = sum(v - 1 for v in duplicates.values())
        runs = sum(
            r[0] == "j" and (i == 0 or dec[i - 1][0] != "j") for i, r in enumerate(dec)
        )
        flags = [
            label
            for cond, label in [
                (coverage < 75, "Low simulated coverage"),
                (spill > 12, "Check edge spill"),
                (short > 0, "Short stitches under 0.3 mm"),
                (rep > 0, "Repeated segments"),
                (runs > max(len(details) * 2, 15), "Frequent travel"),
                (bool(excluded), "Skipped small regions"),
                (max(hits.values()) > 3, "Crowded needle points"),
                (
                    max(abs(dims[0] - wmm), abs(dims[1] - hmm)) > 1,
                    "Size drift over 1 mm",
                ),
            ]
            if cond
        ]
        threads = [
            dict(
                rgb=palette[c],
                hex="#%02x%02x%02x" % palette[c],
                stitches=colorcounts[i],
                sewn_mm=round(lengths[i], 1),
            )
            for i, c in enumerate(order)
        ]
        name = ["Cross grain", "Swept", "Horizontal"][v]
        q = dict(
            candidate=name,
            status="Digital test only",
            width_mm=float(dims[0]),
            height_mm=float(dims[1]),
            hoop_mm=[hw, hh],
            margin_mm=margin,
            fitted_mm=[round(wmm, 2), round(hmm, 2)],
            sewn_stitches=len(lens),
            jump_records=len(jumps),
            jump_sequences=runs,
            jump_distance_mm=round(sum(jumps), 2),
            color_changes=len(order) - 1,
            min_stitch_mm=round(min(lens), 3),
            max_stitch_mm=round(max(lens), 3),
            short_under_0_3mm=short,
            repeated_segments=rep,
            max_hits_at_one_point=max(hits.values()),
            coverage_pct=round(coverage, 2),
            silhouette_iou_pct=round(iou, 2),
            overspill_pct=round(spill, 2),
            binary_roundtrip=True,
            target_pitch_mm=pitch,
            thread_width_model_mm=model,
            thread_order=threads,
            stitches_by_type=dict(counts),
            objects=details,
            skipped_ids=excluded,
            flags=flags,
            limitations=[
                "Coverage is a raster estimate of the combined silhouette. Inspect individual colours.",
                "No explicit trim or locks. Check thread cuts and securing.",
                "No calibrated fabric compensation. Test on scrap.",
            ],
            estimated_minutes_at_700_spm=round(
                len(lens) / 700 + (len(order) - 1) / 6, 2
            ),
        )
        penalty = (
            100
            - iou
            + spill * 0.35
            + short * 50 / len(lens)
            + rep * 100 / len(lens)
            + runs * 0.12
            + sum(jumps) * 0.003
            + len(excluded) * 3
        )
        return penalty, {
            "dst": base64.b64encode(raw).decode(),
            "report": q,
            "sequence": sequence,
        }

    best = None
    trials = []
    for v in range(1 if mode == "run" else 3):
        try:
            score, r = build(v)
        except ValueError as ex:
            trials.append(
                dict(candidate=["Cross grain", "Swept", "Horizontal"][v], error=str(ex))
            )
            continue
        q = r["report"]
        trials.append(
            {
                s: q[s]
                for s in (
                    "candidate",
                    "sewn_stitches",
                    "jump_sequences",
                    "jump_distance_mm",
                    "short_under_0_3mm",
                    "coverage_pct",
                    "silhouette_iou_pct",
                    "flags",
                )
            }
        )
        if best is None or score < best[0]:
            best = (score, r)
    if not best:
        raise ValueError(trials[0]["error"])
    result = best[1]
    q = result["report"]
    q["trials"] = trials
    q["filtered_foreground_pixels"] = int(fg.sum()) - sum(o["area"] for o in objects)
    if q["filtered_foreground_pixels"]:
        q["flags"] = q["flags"] + ["Small colour fragments filtered"]
    q["options"] = opts
    q["version"] = "0.3.0"
    q["trim_count"] = "machine dependent"
    result["source"] = png(
        Image.fromarray(np.where(fg[:, :, None], rgb, 33).astype("uint8"))
    )
    result["preview"] = png(render(result, False))
    result["flat"] = png(render(result, True))
    q["elapsed_seconds"] = round(time.perf_counter() - start, 3)
    return result


def render(result, flat):
    q = result["report"]
    w, h = q["fitted_mm"]
    s = min(28, 2000 / max(w, h))
    W, H = round(w * s) + 26, round(h * s) + 26
    a = np.zeros((H, W, 3), np.uint8)
    a[:] = [27, 33, 43]
    if not flat:
        a[1::3] += 4
        a[:, 1::4] += 3
    last = (W // 2, H // 2)
    th = max(2, int(0.29 * s))
    for k, x, y, c in result["sequence"]:
        p = (round(x * s + W / 2), round(y * s + H / 2))
        if k == "s":
            col = q["thread_order"][c]["rgb"]
            if flat:
                cv2.line(a, last, p, col, 1, cv2.LINE_AA)
            else:
                dx = p[0] - last[0]
                dy = p[1] - last[1]
                L = max(1, math.hypot(dx, dy))
                shine = 0.73 + 0.25 * abs((dx + dy) / L) / 1.415
                cv2.line(a, last, p, tuple(int(z * 0.46) for z in col), th, cv2.LINE_AA)
                cv2.line(
                    a,
                    last,
                    p,
                    tuple(int(z * shine) for z in col),
                    max(1, th - 2),
                    cv2.LINE_AA,
                )
                cv2.line(
                    a,
                    last,
                    p,
                    tuple(min(255, int(z * shine) + 34) for z in col),
                    1,
                    cv2.LINE_AA,
                )
        last = p
    return Image.fromarray(a)
