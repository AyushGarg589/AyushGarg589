import argparse
from datetime import date, timedelta
from html.parser import HTMLParser
from math import hypot
from pathlib import Path


class ContributionCalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.levels = {}

    def handle_starttag(self, tag, attrs):
        if tag != "td":
            return

        attributes = dict(attrs)
        if "ContributionCalendar-day" not in attributes.get("class", "").split():
            return

        day_text = attributes.get("data-date")
        level_text = attributes.get("data-level")
        if day_text is None or level_text is None:
            return

        day = date.fromisoformat(day_text)
        level = int(level_text)
        if level < 0 or level > 4:
            raise ValueError(f"Unexpected contribution level {level} for {day}")
        self.levels[day] = level


def render_svg(levels, palette, snake_color):
    first_day = min(levels)
    last_day = max(levels)
    first_sunday = first_day - timedelta(days=(first_day.weekday() + 1) % 7)
    weeks = (last_day - first_sunday).days // 7 + 1

    cell_size = 10
    gap = 3
    step = cell_size + gap
    left = 20
    top = 36
    width = left * 2 + (weeks - 1) * step + cell_size
    height = top + 7 * step + 18

    points = []
    coordinates = []
    point_indices = {}
    for weekday in range(7):
        columns = range(weeks) if weekday % 2 == 0 else range(weeks - 1, -1, -1)
        for week in columns:
            x = left + week * step + cell_size // 2
            y = top + weekday * step + cell_size // 2
            point_indices[(week, weekday)] = len(points)
            points.append(f"{x},{y}")
            coordinates.append((x, y))
    path = "M " + " L ".join(points)

    cumulative_distances = [0.0]
    for previous, current in zip(coordinates, coordinates[1:]):
        cumulative_distances.append(
            cumulative_distances[-1] + hypot(current[0] - previous[0], current[1] - previous[1])
        )
    total_distance = cumulative_distances[-1]

    cells = []
    for day, level in sorted(levels.items()):
        week = (day - first_sunday).days // 7
        weekday = (day.weekday() + 1) % 7
        x = left + week * step
        y = top + weekday * step
        eat_progress = cumulative_distances[point_indices[(week, weekday)]] / total_distance
        reset_progress = max(0.0, eat_progress - 0.025)
        fade_progress = min(1.0, eat_progress + 0.008)
        animation = ""
        if level > 0:
            animation = (
                f'<animate attributeName="opacity" values="0.12;1;1;0.12;0.12" '
                f'keyTimes="0;{reset_progress:.6f};{eat_progress:.6f};'
                f'{fade_progress:.6f};1" dur="40s" repeatCount="indefinite" />'
            )
        cells.append(
            f'<rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" '
            f'rx="2" fill="{palette[level]}"><title>{day.isoformat()} '
            f'· contribution level {level}</title>{animation}</rect>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title description">
  <title id="title">GitHub contribution snake</title>
  <desc id="description">Contribution activity over the last year with an animated snake moving across the calendar.</desc>
  <text x="{left}" y="20" font-family="Segoe UI, Arial, sans-serif" font-size="12" fill="{snake_color}">CONTRIBUTIONS · LAST YEAR</text>
  {''.join(cells)}
  <path id="snake-path" d="{path}" pathLength="1000" fill="none" stroke="{snake_color}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="18 982" opacity="0.9">
    <animate attributeName="stroke-dashoffset" from="0" to="-1000" dur="40s" repeatCount="indefinite" />
  </path>
  <circle r="4" fill="{snake_color}">
    <animateMotion dur="40s" repeatCount="indefinite" rotate="auto">
      <mpath href="#snake-path" />
    </animateMotion>
  </circle>
</svg>
"""


def main():
    parser = argparse.ArgumentParser(
        description="Generate animated contribution snake SVGs from GitHub's public calendar."
    )
    parser.add_argument("calendar_html", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()

    calendar = ContributionCalendarParser()
    calendar.feed(args.calendar_html.read_text(encoding="utf-8"))
    if not calendar.levels:
        parser.error("No GitHub contribution cells were found in the calendar HTML.")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    light_palette = ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"]
    dark_palette = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
    outputs = {
        "github-snake.svg": render_svg(calendar.levels, light_palette, "#0969da"),
        "github-snake-dark.svg": render_svg(calendar.levels, dark_palette, "#58a6ff"),
    }

    for filename, svg in outputs.items():
        (args.output_dir / filename).write_text(svg, encoding="utf-8")
        print(f"Generated {args.output_dir / filename}")


if __name__ == "__main__":
    main()
