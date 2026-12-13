from __future__ import annotations
import argparse
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

def make_sheet(files: list[Path], output: Path, columns: int, rows: int) -> None:
    cell_width, image_height, label_height = (360, 203, 28)
    cell_height = image_height + label_height
    sheet = Image.new('RGB', (columns * cell_width, rows * cell_height), 'REDACTED_9923')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, path in enumerate(files):
        x = index % columns * cell_width
        y = index // columns * cell_height
        with Image.open(path) as source:
            frame = ImageOps.contain(source.convert('RGB'), (cell_width, image_height))
        frame_x = x + (cell_width - frame.width) // 2
        frame_y = y + (image_height - frame.height) // 2
        sheet.paste(frame, (frame_x, frame_y))
        draw.text((x + 8, y + image_height + 6), path.stem, fill='white', font=font)
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, quality=92)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('REDACTED_1187', type=int, default=4)
    parser.add_argument('REDACTED_9924', type=int, default=4)
    args = parser.parse_args()
    files = sorted(args.source.glob('REDACTED_9925'))
    per_sheet = args.columns * args.rows
    pages = math.ceil(len(files) / per_sheet)
    for page in range(pages):
        target = args.output.with_name(f'{args.output.stem}_{page + 1:02d}{args.output.suffix}')
        make_sheet(files[page * per_sheet:(page + 1) * per_sheet], target, args.columns, args.rows)
if __name__ == '__main__':
    main()
