"""Draws the stats card of the profile: python3 draw.py <login> <file.svg>. Needs GITHUB_TOKEN."""
import base64
import json
import os
import random
import sys
import urllib.request
from pathlib import Path

QUERY = """query($login: String!) { user(login: $login) {
  followers { totalCount }
  pullRequests { totalCount }
  issues { totalCount }
  repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, orderBy: {field: STARGAZERS, direction: DESC}) {
    nodes { stargazerCount }
  }
  contributionsCollection {
    totalCommitContributions
    contributionCalendar { totalContributions weeks { contributionDays { contributionLevel weekday } } }
  }
} }"""

WIDTH, HEIGHT = 1200, 470
MOSS = ["#596e2d", "#637a33", "#50642a", "#6b8338", "#4a5d26"]
# Bare earth for a quiet day, then more and more moss. The last one is a day in bloom.
LEVELS = {
    "NONE": "#3b2f22",
    "FIRST_QUARTILE": "#5f7a2c",
    "SECOND_QUARTILE": "#86a83c",
    "THIRD_QUARTILE": "#b9d65c",
    "FOURTH_QUARTILE": "#ffd23e",
}


def load(login):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as answer:
        result = json.load(answer)
    if result.get("errors") or not result["data"]["user"]:
        sys.exit(f"GitHub did not send the numbers, the old card stays: {result.get('errors')}")
    return result["data"]["user"]


def panel(x, y, width, height, step, fill, opacity=1):
    """A box with the stepped corners of pixels."""
    inner_w, inner_h = width - 2 * step, height - 2 * step
    return (f'<path fill="{fill}" opacity="{opacity}" d="M{x + step} {y}h{inner_w}v{step}h{step}v{inner_h}h-{step}v{step}'
            f'h-{inner_w}v-{step}h-{step}v-{inner_h}h{step}z"/>')


def text(x, y, size, fill, words, anchor="start"):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}">{words}</text>'


def draw(user):
    work = user["contributionsCollection"]
    calendar = work["contributionCalendar"]
    weeks = calendar["weeks"][-53:]
    total = calendar["totalContributions"]
    noise = random.Random(4)
    tile = "".join(f'<path fill="{noise.choices(MOSS, [6, 3, 3, 1, 2])[0]}" d="M{x * 25} {y * 25}h25v25h-25z"/>'
                   for x in range(16) for y in range(8))

    cell, gap = 17, 4
    left, top = (WIDTH - 53 * (cell + gap) + gap) // 2, 128
    days = []
    for column, week in enumerate(weeks):
        x = left + column * (cell + gap)
        blocks = {}
        for day in week["contributionDays"]:
            y = top + day["weekday"] * (cell + gap)
            blocks.setdefault(day["contributionLevel"], []).append(f"M{x} {y}h{cell}v{cell}h-{cell}z")
        earth = " ".join(sum(blocks.values(), []))
        days.append(f'<path fill="{LEVELS["NONE"]}" d="{earth}"/>')
        grown = "".join(f'<path fill="{LEVELS[level]}" d="{" ".join(shapes)}"/>'
                        for level, shapes in blocks.items() if level != "NONE")
        if grown:
            days.append(f'<g class="grow" style="animation-delay:{column * .045:.2f}s">{grown}</g>')

    numbers = [
        ("Stars", sum(one["stargazerCount"] for one in user["repositories"]["nodes"]), "#ffd23e"),
        ("Commits", work["totalCommitContributions"], "#55ff55"),
        ("Pull requests", user["pullRequests"]["totalCount"], "#c98bff"),
        ("Issues", user["issues"]["totalCount"], "#ff8a9c"),
        ("Followers", user["followers"]["totalCount"], "#6cc8ff"),
    ]
    wide = (WIDTH - 80) / len(numbers)
    row = "".join(text(40 + wide * (i + .5), 372, 56, colour, f"{value:,}", "middle")
                  + text(40 + wide * (i + .5), 414, 32, "#fff", name, "middle")
                  for i, (name, value, colour) in enumerate(numbers))

    font = base64.b64encode((Path(__file__).parent / "pixel.woff2").read_bytes()).decode()
    title = f"{total:,} contribution{'' if total == 1 else 's'} in the last year"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{title}"><style>'
        f"@font-face{{font-family:Pixel;src:url(data:font/woff2;base64,{font})}}text{{font-family:Pixel,monospace}}"
        ".grow{animation:grow 14s steps(5) infinite backwards}"
        "@keyframes grow{0%{opacity:0;transform:translateY(16px)}5%,94%{opacity:1;transform:none}100%{opacity:0;transform:none}}"
        "@media(prefers-reduced-motion:reduce){.grow{animation:none}}</style>"
        f'<defs><pattern id="moss" width="400" height="200" patternUnits="userSpaceOnUse" shape-rendering="crispEdges">{tile}</pattern></defs>'
        + panel(0, 0, WIDTH, HEIGHT, 10, "url(#moss)") + panel(0, 0, WIDTH, HEIGHT, 10, "#0b1206", .42)
        + panel(24, 24, WIDTH - 48, HEIGHT - 48, 8, "#0b0e08", .78)
        + text(left, 92, 52, "#fff", title) + "".join(days) + row + "</svg>\n"
    )


if __name__ == "__main__":
    card = draw(load(sys.argv[1]))
    Path(sys.argv[2]).write_text(card, encoding="utf-8")
