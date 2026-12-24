"""How each person stands, sits or kneels. x right, y forward, z up, in meters."""
import numpy as np
from scipy.spatial.transform import Rotation as R

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
SIDE = {"L": -1, "R": 1}


def arms_out(b):
    for s, S in SIDE.items():
        b.aim("upperarm01." + s, "lowerarm01." + s, np.array([S, 0, -.06]))
        b.aim("lowerarm01." + s, "wrist." + s, np.array([S, 0, -.06]))


def fingers(b, s, curl, thumb=20, spread=0, index=None):
    """curl: degrees at each joint, from index to little finger the same or a list."""
    M = b.matrices()
    a, c = b.world("finger2-1." + s, M=M), b.world("finger5-1." + s, M=M)
    w = b.world("wrist." + s, M=M)
    across = (c - a) / np.linalg.norm(c - a)
    palm = np.cross(b.world("finger3-1." + s, M=M) - w, across) * SIDE[s]   # points out of the palm
    curl = [curl] * 4 if np.isscalar(curl) else curl
    for k in range(4):
        for j in range(1, 4):
            deg = curl[k] * (1.0 if j < 3 else .6)
            b.turn_world(f"finger{k + 2}-{j}.{s}", R.from_rotvec(across * np.radians(deg) * -SIDE[s]))
    d = b.world("finger1-3." + s) - b.world("finger1-1." + s)
    toward = palm / np.linalg.norm(palm)
    ax = np.cross(d / np.linalg.norm(d), toward)
    ax /= np.linalg.norm(ax)
    for j, g in ((1, .5), (2, .8), (3, .8)):
        b.turn_world(f"finger1-{j}.{s}", R.from_rotvec(ax * np.radians(thumb * g)))


def thumb_over(b, s):
    """Lays the thumb across the closed fingers, as anyone holding a stick does."""
    for _ in range(14):
        for j, limit in ((3, .10), (2, .10), (1, .06)):
            M = b.matrices()
            tip = b.world("finger1-3." + s, True, M)
            fist = np.mean([b.world(f"finger{i}-{k}.{s}", M=M) for i in (2, 3) for k in (1, 2, 3)], 0)
            mid = b.world("finger2-3." + s, M=M)
            goal = mid + (mid - fist) / np.linalg.norm(mid - fist) * .016
            at = b.world(f"finger1-{j}.{s}", M=M)
            p, q = (tip - at) / np.linalg.norm(tip - at), (goal - at) / np.linalg.norm(goal - at)
            ax = np.cross(p, q)
            n = np.linalg.norm(ax)
            if n > 1e-4:
                b.turn_world(f"finger1-{j}.{s}", R.from_rotvec(ax / n * min(limit, np.arcsin(min(1, n)))))


def hand(b, s, along, palm):
    """Point the hand along a direction with the palm facing another."""
    M = b.matrices()
    w = b.world("wrist." + s, M=M)
    d = b.world("finger3-1." + s, M=M) - w
    c = b.world("finger5-1." + s, M=M) - b.world("finger2-1." + s, M=M)
    n = np.cross(d, c) * SIDE[s]                       # out of the palm

    def frame(a, q):
        a = a / np.linalg.norm(a)
        q = q - a * np.dot(a, q)
        q = q / np.linalg.norm(q)
        return np.stack([a, q, np.cross(a, q)], 1)
    rot = R.from_matrix(frame(np.array(along, float), np.array(palm, float)) @ frame(d, n).T)
    # share the twist with the forearm so the wrist does not wring
    f = b.world("wrist." + s) - b.world("lowerarm01." + s)
    f /= np.linalg.norm(f)
    v = rot.as_rotvec()
    b.turn_world("lowerarm02." + s, R.from_rotvec(f * np.dot(v, f) * .55))
    M = b.matrices()
    d = b.world("finger3-1." + s, M=M) - b.world("wrist." + s, M=M)
    c = b.world("finger5-1." + s, M=M) - b.world("finger2-1." + s, M=M)
    n = np.cross(d, c) * SIDE[s]
    b.turn_world("wrist." + s, R.from_matrix(frame(np.array(along, float), np.array(palm, float)) @ frame(d, n).T))


def arm(b, s, target, pole=None):
    S = SIDE[s]
    return b.ik("upperarm01." + s, "lowerarm01." + s, "wrist." + s, np.array(target, float), pole or (S * .5, -.8, -.5))


def leg(b, s, ankle, pole=None, toe=None, down=0.0):
    S = SIDE[s]
    # the knee joint sits in lowerleg01, the hip in upperleg01
    miss = b.ik("upperleg01." + s, "lowerleg01." + s, "foot." + s, np.array(ankle, float), pole or (S * .18, 1, 0))
    toe = toe or (S * .22, 1, 0)
    t = np.array(toe, float)
    t = t / np.linalg.norm(t)
    M = b.matrices()
    now = M[b.at["foot." + s]][:3, :3] @ rest_foot(b, s)
    want = R.from_rotvec(np.cross(t, (0, 0, 1)) * np.radians(-down)).apply(t)
    have_up = M[b.at["foot." + s]][:3, :3] @ np.array([0, 0, 1.])

    def frame(a, q):
        a = a / np.linalg.norm(a)
        q = q - a * np.dot(a, q)
        q = q / np.linalg.norm(q)
        return np.stack([a, q, np.cross(a, q)], 1)
    up = R.from_rotvec(np.cross(t, (0, 0, 1)) * np.radians(-down)).apply([0, 0, 1.])
    b.turn_world("foot." + s, R.from_matrix(frame(want, up) @ frame(now, have_up).T))
    return miss


def rest_foot(b, s):
    d = b.head[b.at["toe3-1." + s]] - b.head[b.at["foot." + s]]
    d[2] = 0
    return d / np.linalg.norm(d)


def ankle_height(b):
    return b.head[b.at["foot.L"]][2]


def spine(b, lean=0, side=0, twist=0):
    """Spread over the back, lean forward positive."""
    for n in ("spine05", "spine04", "spine03", "spine02", "spine01"):
        b.turn_world(n, R.from_rotvec(np.radians([-lean / 5, side / 5, twist / 5])))


def head(b, nod=0, side=0, twist=0):
    for n, g in (("neck01", .25), ("neck02", .25), ("neck03", .2), ("head", .3)):
        b.turn_world(n, R.from_rotvec(np.radians([-nod * g, side * g, twist * g])))


def relaxed(b, s, out=.16, fwd=.10, bend=.22):
    S = SIDE[s]
    b.aim("upperarm01." + s, "lowerarm01." + s, np.array([S * out, -.06, -1.]))
    b.aim("lowerarm01." + s, "wrist." + s, np.array([S * .03, bend, -1.]))
    hand(b, s, (S * .02, .12, -1), (-S * 1, -.25, 0))
    fingers(b, s, [16, 20, 24, 28], 16)


# --- the people ---------------------------------------------------------------------------

def shepherd(b):
    k = b.height / 1.72
    a = ankle_height(b)
    b.shift = np.array([.025, 0, -.012])
    b.turn("root", Y, -2.5)
    spine(b, 2, 4, 6)
    head(b, 3, -3, -6)
    leg(b, "R", (.10, -.02, a))
    leg(b, "L", (-.15, .13, a), toe=(-.4, 1, 0))
    staff = np.array([.36, .27, 0]) * k
    grip = staff + [0, 0, 1.17 * k]
    arm(b, "R", grip + np.array([-.025, -.085, -.015]), (.7, -.4, -.8))
    hand(b, "R", (-.25, .85, .35), (.75, .35, 0))
    fingers(b, "R", [58, 60, 62, 64], 25)
    thumb_over(b, "R")
    relaxed(b, "L", .17)
    return dict(staff=staff)


def watcher(b):
    a = ankle_height(b)
    b.shift = np.array([-.02, 0, -.010])
    b.turn("root", Y, 2)
    spine(b, -1, -3, -4)
    head(b, -3, 1, 4)
    leg(b, "L", (-.105, -.03, a))
    leg(b, "R", (.16, .10, a), toe=(.45, 1, 0))
    relaxed(b, "R", .16)
    arm(b, "L", (-.07, .235, 1.14), (-.8, -.3, -.9))
    hand(b, "L", (.85, .25, .25), (-.1, -1, .1))
    fingers(b, "L", [52, 56, 60, 62], 35)
    return {}


def elder(b, seat=.24):
    a = ankle_height(b)
    hip = b.head[b.at["upperleg01.L"]][2]
    b.shift = np.array([0, -.16, seat + .085 - hip])
    b.turn("root", X, 8)
    spine(b, 27, 1, 3)
    head(b, -13, 2, -3)
    leg(b, "R", (.115, .30, a), (.35, 1, 1), toe=(.2, 1, 0))
    leg(b, "L", (-.13, .23, a), (-.35, 1, 1), toe=(-.25, 1, 0))
    kr, kl = b.world("lowerleg01.R"), b.world("lowerleg01.L")
    arm(b, "R", kr + [-.05, .015, .075], (.9, -.5, -.3))
    hand(b, "R", (-.65, .6, -.45), (-.1, -.2, -1))
    fingers(b, "R", [20, 24, 28, 32], 18)
    arm(b, "L", kl + [.10, .01, .10], (-.9, -.5, -.3))
    hand(b, "L", (.75, .55, -.25), (.1, -.2, -1))
    fingers(b, "L", [16, 20, 25, 30], 14)
    return dict(seat=seat)


def grinder(b, reach=.60, height=.205):
    a = ankle_height(b)
    hip = b.head[b.at["upperleg01.L"]][2]
    b.shift = np.array([0, -.10, .30 - hip])
    b.turn("root", X, -22)
    spine(b, 20, 0, 0)
    head(b, 0, 2, 0)
    for s, S in SIDE.items():
        h = b.world("upperleg01." + s)
        knee = np.array([S * .13, .29, .062])
        b.aim("upperleg01." + s, "lowerleg01." + s, knee - h)
        kn = b.world("lowerleg01." + s)
        b.aim("lowerleg01." + s, "foot." + s, np.array([S * .085, -.20, .065]) - kn)
        M = b.matrices()
        foot = M[b.at["foot." + s]][:3, :3] @ rest_foot(b, s)
        b.turn_world("foot." + s, R.from_rotvec(shortest(foot, np.array([-S * .12, -1, -.30]))))
        wrist = np.array([S * .075, reach - .115, height + .055])
        arm(b, s, wrist, (S * 1.0, -.5, .1))
        hand(b, s, (-S * .08, .93, -.35), (0, -.35, -1))
        fingers(b, s, [18, 20, 20, 18], 10)
    return dict(reach=reach, height=height)


def jar_woman(b):
    a = ankle_height(b)
    b.shift = np.array([.035, 0, -.014])
    b.turn("root", Y, -4)
    spine(b, -1, 7, 0)
    head(b, 2, -3, -8)
    leg(b, "R", (.095, -.01, a))
    leg(b, "L", (-.14, .09, a), toe=(-.4, 1, 0))
    relaxed(b, "R", .20, bend=.3)
    jar = np.array([-.245, .085, .93])                    # the middle of the jar on her hip
    arm(b, "L", jar + [-.135, .115, .06], (-1, -.55, -.1))
    hand(b, "L", (.55, .80, -.12), (.85, -.5, -.05))
    fingers(b, "L", [20, 20, 22, 24], 6)
    return dict(jar=jar)


def mender(b, seat=.36):
    a = ankle_height(b)
    hip = b.head[b.at["upperleg01.L"]][2]
    b.shift = np.array([0, -.16, seat + .095 - hip])
    b.turn("root", X, 4)
    spine(b, 26, 0, 0)
    head(b, 21, 0, 4)
    leg(b, "R", (.19, .27, a), (.6, 1, 1), toe=(.45, 1, 0))
    leg(b, "L", (-.17, .36, a), (-.5, 1, 1), toe=(-.3, 1, 0))
    work = np.array([-.01, .235, seat + .33])
    arm(b, "L", work + [-.105, -.035, -.005], (-1, -.4, -.5))
    hand(b, "L", (.80, .50, .05), (.35, -.45, .75))
    fingers(b, "L", [42, 46, 50, 52], 40)
    arm(b, "R", work + [.13, -.02, .055], (1, -.4, -.5))
    hand(b, "R", (-.80, .45, -.25), (-.3, -.7, -.6))
    fingers(b, "R", [48, 56, 62, 64], 44)
    return dict(seat=seat, work=work)


def child(b):
    a = ankle_height(b)
    b.shift = np.array([-.022, 0, -.010])
    b.turn("root", Y, 4)
    spine(b, 0, -6, 5)
    head(b, -7, 5, -5)
    leg(b, "L", (-.08, -.01, a))
    leg(b, "R", (.14, .09, a), toe=(.35, 1, 0))
    relaxed(b, "L", .2, bend=.25)
    relaxed(b, "R", .2, bend=.5)
    fingers(b, "R", [34, 36, 38, 38], 26)
    return {}


def wanderer(b):
    """The pose the fighting body is built in: between standing and fighting, so no move strains the cloth much."""
    a = ankle_height(b)
    for s, S in SIDE.items():
        leg(b, s, (S * .115, 0, a), toe=(S * .16, 1, 0))
        b.aim("upperarm01." + s, "lowerarm01." + s, np.array([S * .34, .02, -1.]))
        b.aim("lowerarm01." + s, "wrist." + s, np.array([S * .10, .42, -1.]))
        hand(b, s, (S * .10, .42, -1), (-S, -.1, .1))
        fingers(b, s, [62, 64, 66, 68] if s == "R" else [44, 48, 50, 52], 50 if s == "R" else 34)
    return {}


def shortest(a, c):
    a, c = a / np.linalg.norm(a), c / np.linalg.norm(c)
    v = np.cross(a, c)
    s = np.linalg.norm(v)
    return v / max(s, 1e-9) * np.arctan2(s, a @ c)
