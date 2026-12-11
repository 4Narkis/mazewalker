"""make_logo.py – regenerates assets/logo.svg + assets/icon.svg: a seeded maze with the solved path glowing to the centre + a stroke-built wordmark. Usage: python3 tools/make_logo.py assets"""
import random, sys
OUT = sys.argv[1]
N = 11                     # maze cells per side (odd → real centre cell)
SEED = 11
random.seed(int(sys.argv[2]) if len(sys.argv) > 2 else SEED)   # fixed → same logo every run

# ── maze (depth-first carve) ──
walls = {(x, y): {"N", "S", "E", "W"} for x in range(N) for y in range(N)}
D = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}; OPP = {"N": "S", "S": "N", "E": "W", "W": "E"}
seen, stack = {(0, 0)}, [(0, 0)]
while stack:
    x, y = stack[-1]
    nb = [(d, x + dx, y + dy) for d, (dx, dy) in D.items() if 0 <= x + dx < N and 0 <= y + dy < N and (x + dx, y + dy) not in seen]
    if not nb:
        stack.pop(); continue
    d, nx, ny = random.choice(nb)
    walls[(x, y)].discard(d); walls[(nx, ny)].discard(OPP[d]); seen.add((nx, ny)); stack.append((nx, ny))
walls[(0, 0)].discard("W")                                   # entrance
# ── solve to centre (BFS) ──
c = (N // 2, N // 2); prev = {(0, 0): None}; q = [(0, 0)]
while q:
    cur = q.pop(0)
    if cur == c: break
    for d, (dx, dy) in D.items():
        nxt = (cur[0] + dx, cur[1] + dy)
        if d not in walls[cur] and nxt in walls and nxt not in prev:
            prev[nxt] = cur; q.append(nxt)
path = []; cur = c
while cur: path.append(cur); cur = prev[cur]
path.reverse()

def maze_svg(ox, oy, size):
    s = size / N; out = []
    for (x, y), w in walls.items():
        X, Y = ox + x * s, oy + y * s
        if "N" in w: out.append(f"M{X:.1f} {Y:.1f}h{s:.1f}")
        if "W" in w: out.append(f"M{X:.1f} {Y:.1f}v{s:.1f}")
        if x == N - 1 and "E" in w: out.append(f"M{X+s:.1f} {Y:.1f}v{s:.1f}")
        if y == N - 1 and "S" in w: out.append(f"M{X:.1f} {Y+s:.1f}h{s:.1f}")
    pts = [(ox - s * 0.9, oy + s / 2)] + [(ox + x * s + s / 2, oy + y * s + s / 2) for x, y in path]
    p = "M" + " L".join(f"{a:.1f} {b:.1f}" for a, b in pts)
    cx, cy = pts[-1]
    return f'''
  <path d="{' '.join(out)}" stroke="url(#wall)" stroke-width="{s*0.16:.1f}" stroke-linecap="square" fill="none" opacity="0.9"/>
  <path d="{p}" stroke="#ff2e88" stroke-width="{s*0.34:.1f}" stroke-linejoin="round" stroke-linecap="round" fill="none" filter="url(#glow)" opacity="0.55"/>
  <path d="{p}" stroke="#ffd1e6" stroke-width="{s*0.12:.1f}" stroke-linejoin="round" stroke-linecap="round" fill="none"/>
  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s*0.42:.1f}" fill="#ff9a3c" filter="url(#glow)"/>
  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s*0.2:.1f}" fill="#fff4e0"/>'''

# ── wordmark: own stroke letters on a 4×6 grid ──
G = {"M": ["0,6 0,0 2,3 4,0 4,6"], "A": ["0,6 2,0 4,6", "0.8,3.8 3.2,3.8"], "Z": ["0,0 4,0 0,6 4,6"],
     "E": ["4,0 0,0 0,6 4,6", "0,3 3,3"], "W": ["0,0 0,6 2,3 4,6 4,0"], "L": ["0,0 0,6 4,6"],
     "K": ["0,0 0,6", "0,3.2 1,3.2 4,0", "1,3.2 4,6"], "R": ["0,6 0,0 3,0 4,1 4,2 3,3 0,3", "2,3 4,6"]}
def word(text, ox, oy, u, gap=2.2):
    out = []
    for i, ch in enumerate(text):
        bx = ox + i * (4 + gap) * u
        for line in G[ch]:
            pts = " ".join(f"{bx + float(a) * u:.1f},{oy + float(b) * u:.1f}" for a, b in (p.split(",") for p in line.split()))
            out.append(f'<polyline points="{pts}"/>')
    return "\n    ".join(out)

DEFS = '''<defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0b0f1e"/><stop offset="1" stop-color="#1a0b1f"/></linearGradient>
    <linearGradient id="wall" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#22e4ff"/><stop offset="1" stop-color="#1f7bff"/></linearGradient>
    <linearGradient id="txt" gradientUnits="userSpaceOnUse" x1="380" y1="0" x2="940" y2="0"><stop offset="0" stop-color="#22e4ff"/><stop offset="0.55" stop-color="#b98cff"/><stop offset="1" stop-color="#ff2e88"/></linearGradient>
    <filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <filter id="soft" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="#ffffff" opacity="0.035"/></pattern>
  </defs>'''

icon = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <title>MazeWalker</title>
  {DEFS}
  <rect width="512" height="512" rx="96" fill="url(#bg)"/>
  <rect width="512" height="512" rx="96" fill="url(#scan)"/>
  <rect x="10" y="10" width="492" height="492" rx="88" fill="none" stroke="#ff2e88" stroke-opacity="0.25" stroke-width="2"/>{maze_svg(86, 86, 340)}
</svg>
'''
u = 9.5
banner = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 320" width="1280" height="320">
  <title>MazeWalker</title>
  {DEFS}
  <rect width="1280" height="320" rx="28" fill="url(#bg)"/>
  <rect width="1280" height="320" rx="28" fill="url(#scan)"/>
  <path d="M0 250 H1280" stroke="#ff9a3c" stroke-opacity="0.18" stroke-width="1"/>
  <path d="M0 262 H1280" stroke="#ff9a3c" stroke-opacity="0.10" stroke-width="1"/>{maze_svg(72, 52, 216)}
  <g fill="none" stroke="url(#txt)" stroke-width="{u*0.9:.1f}" stroke-linecap="square" stroke-linejoin="miter" filter="url(#soft)">
    {word("MAZEWALKER", 380, 112, u)}
  </g>
  <text x="382" y="232" font-family="ui-monospace, 'JetBrains Mono', 'DejaVu Sans Mono', monospace" font-size="20" letter-spacing="3" fill="#8fa3c8">WIREGUARD · TAILSCALE · FIND WHERE THE TUNNEL BREAKS</text>
</svg>
'''
open(f"{OUT}/icon.svg", "w").write(icon); open(f"{OUT}/logo.svg", "w").write(banner)
print("path length", len(path))
